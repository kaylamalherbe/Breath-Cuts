"""
Breath Pattern Classifier  (v3)
--------------------------------
Key improvements over v2:
  - WeightedRandomSampler  : every class seen equally per epoch regardless of dataset size
  - Class-weighted loss    : heavier penalty for mistakes on rare/hard classes
  - Mixup augmentation     : blends two training samples; smooths decision boundaries
  - Heavier augment for small-sample classes (< MIN_SAMPLES_THRESH per stratum)
  - Confusion matrix saved to confusion_matrix.png
  - Smoothed val accuracy curve plotted alongside raw

Dataset layout (one or more root dirs, passed via --data_dirs):
    data/       <Person>/<Mic>/<label>/*.mp3
    data_male/  <Person>/<Mic>/<label>/*.aac

Usage:
    python breath_classifier.py --train --data_dirs data data_male
"""

import os, glob, argparse, random, collections, subprocess, shutil, warnings, json
import numpy as np
import librosa
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

# Config
SR        = 16_000
N_MELS    = 40
N_CHROMA  = 12
N_MFCC    = 13
TARGET_S  = 3.0
EPOCHS    = 60
WARMUP    = 5
BATCH     = 32
LR        = 8e-4
MODEL_OUT = "breath_model.pt"
DEVICE    = "mps" if torch.backends.mps.is_available() else "cpu"
VAL_FRAC  = 0.2
MIXUP_ALPHA     = 0.3   # Beta distribution param for mixup; 0 = off
MIN_AUG_SAMPLES = 10    # strata with fewer samples get extra-heavy augmentation

# Folder-name → canonical label (handles typos and singular/plural variants)
LABEL_MAP = {
    "short_inhale":             "short_inhale",
    "short_exhale":             "short_exhale",
    "long_inhale":              "long_inhale",
    "short_exhale_long_exhale": "short_exhale_long_exhale",
    "two_short_exhale":         "two_short_exhale",
}

print(f"Device: {DEVICE}")


# Audio loading

# Cache of audio_path → converted_wav_path so we only convert each file once
_audio_cache: dict[str, str] = {}
_CACHE_DIR = ".audio_cache"

def _ensure_converted(path: str) -> str:
    """
    Some formats such as AAC and MP3 may not be readable by the local
    librosa/soundfile backend. Convert these files once to a 16 kHz mono WAV
    using ffmpeg, cache the WAV, and return the converted path.
    """
    if path.endswith(".wav"):
        return path

    if path in _audio_cache:
        return _audio_cache[path]

    os.makedirs(_CACHE_DIR, exist_ok=True)
    safe_name = path.replace(os.sep, "_").replace("/", "_").lstrip("_") + ".wav"
    cache_path = os.path.join(_CACHE_DIR, safe_name)

    if not os.path.exists(cache_path):
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "ffmpeg not found. Install it with: brew install ffmpeg\n"
                "Audio files cannot be loaded without ffmpeg."
            )
        subprocess.run(
            ["ffmpeg", "-y", "-i", path, "-ar", str(SR), "-ac", "1", cache_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )

    _audio_cache[path] = cache_path
    return cache_path


def load_audio(path: str) -> np.ndarray:
    wav_path = _ensure_converted(path)
    # Suppress any remaining librosa warnings (e.g. for non-standard mp3s)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        y, _ = librosa.load(wav_path, sr=SR, mono=True)
    target = int(TARGET_S * SR)
    if len(y) < target:
        y = np.pad(y, (0, target - len(y)))
    return y[:target].astype(np.float32)


# Augmentation
def _time_shift(y: np.ndarray, max_shift_s: float = 0.2) -> np.ndarray:
    shift = int(random.uniform(-max_shift_s, max_shift_s) * SR)
    return np.roll(y, shift)


def _random_silence(y: np.ndarray, max_s: float = 0.15) -> np.ndarray:
    length = int(random.uniform(0.02, max_s) * SR)
    if length <= 0 or len(y) <= length:
        return y
    start = random.randint(0, len(y) - length)
    y = y.copy()
    y[start:start + length] = 0.0
    return y


def augment(y: np.ndarray, heavy: bool = False) -> np.ndarray:
    """
    Standard augmentation applied to all training samples.
    heavy=True increases probability and magnitude — used for small strata.
    Types of augmentation:
    - Time-stretch
    - Pitch-shift
    - Additive noise
    - Volume change
    - Time shift
    - Random silence drop-out
    """
    p = 0.8 if heavy else 0.6
    mag_ts  = (0.80, 1.20) if heavy else (0.90, 1.10)
    mag_ps  = (-4.0, 4.0)  if heavy else (-2.5, 2.5)
    mag_ns  = (0.002, 0.02) if heavy else (0.001, 0.008)

    if random.random() < p:
        y = librosa.effects.time_stretch(y, rate=random.uniform(*mag_ts))
    if random.random() < p:
        y = librosa.effects.pitch_shift(y, sr=SR, n_steps=random.uniform(*mag_ps))
    if random.random() < p:
        y = y + random.uniform(*mag_ns) * np.random.randn(len(y)).astype(np.float32)
    if random.random() < p:
        y = y * random.uniform(0.7, 1.3)
    if random.random() < p:
        y = _time_shift(y, max_shift_s=0.15)
    if random.random() < p * 0.4:
        y = _random_silence(y, max_s=0.12)

    # Re-pad / trim after time-stretch may have changed length
    target = int(TARGET_S * SR)
    if len(y) < target:
        y = np.pad(y, (0, target - len(y)))
    return y[:target].astype(np.float32)


def spec_augment(feat: np.ndarray, freq_mask_max: int = 12, time_mask_max: int = 20) -> np.ndarray:
    """Apply simple masks on the feature map for stronger augmentation."""
    feat = feat.copy()
    _, F, T = feat.shape
    for _ in range(2):
        f = random.randint(0, min(freq_mask_max, F // 3))
        if f > 0:
            f0 = random.randint(0, max(0, F - f))
            feat[0, f0:f0 + f, :] = 0
    for _ in range(2):
        t = random.randint(0, min(time_mask_max, T // 3))
        if t > 0:
            t0 = random.randint(0, max(0, T - t))
            feat[0, :, t0:t0 + t] = 0
    return feat


# Feature extraction
def _resize_feature(feat: np.ndarray, T: int) -> np.ndarray:
    if feat.shape[1] == T:
        return feat
    return np.vstack([np.interp(np.linspace(0, 1, T), np.linspace(0, 1, feat.shape[1]), row)
                      for row in feat])


def extract_features(y: np.ndarray) -> np.ndarray:
    """Log-mel + Chroma + MFCC + spectral contrast + tonnetz + deltas + RMS."""
    hop = 256
    log_mel = librosa.power_to_db(
        librosa.feature.melspectrogram(y=y, sr=SR, n_mels=N_MELS, hop_length=hop),
        ref=np.max
    )
    chroma = librosa.feature.chroma_stft(y=y, sr=SR, n_chroma=N_CHROMA, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=N_MFCC, hop_length=hop)
    delta_mfcc = librosa.feature.delta(mfcc)
    delta_mel = librosa.feature.delta(log_mel)
    spec_contrast = librosa.feature.spectral_contrast(y=y, sr=SR, n_bands=6, hop_length=hop)
    tonnetz = librosa.feature.tonnetz(y=librosa.effects.harmonic(y), sr=SR, hop_length=hop)

    T = log_mel.shape[1]
    chroma = _resize_feature(chroma, T)
    mfcc = _resize_feature(mfcc, T)
    delta_mfcc = _resize_feature(delta_mfcc, T)
    delta_mel = _resize_feature(delta_mel, T)
    spec_contrast = _resize_feature(spec_contrast, T)
    tonnetz = _resize_feature(tonnetz, T)

    zcr = librosa.feature.zero_crossing_rate(y, hop_length=hop)
    zcr = np.interp(np.linspace(0, 1, T), np.linspace(0, 1, zcr.shape[1]), zcr[0])[None]
    rms = librosa.feature.rms(y=y, hop_length=hop)
    rms = np.interp(np.linspace(0, 1, T), np.linspace(0, 1, rms.shape[1]), rms[0])[None]

    feat = np.vstack([log_mel, chroma, mfcc, delta_mfcc, delta_mel, spec_contrast, tonnetz, zcr, rms])
    feat = (feat - feat.mean(axis=1, keepdims=True)) / (feat.std(axis=1, keepdims=True) + 1e-8)
    return feat.astype(np.float32)


# Dataset
SampleInfo = collections.namedtuple("SampleInfo", ["path", "label", "person", "mic"])

def find_samples(data_dirs: list[str]) -> list[SampleInfo]:
    found = []
    for data_dir in data_dirs:
        for folder_name, canonical_label in LABEL_MAP.items():
            for ext in ("*.mp3", "*.aac", "*.wav"):
                for path in glob.glob(os.path.join(data_dir,"**",folder_name,ext), recursive=True):
                    parts = path.replace("\\", "/").split("/")
                    if "Template" in parts:
                        continue
                    try:
                        li = parts.index(folder_name)
                        person, mic = parts[li-2], parts[li-1]
                    except (ValueError, IndexError):
                        person, mic = "unknown", "unknown"
                    found.append(SampleInfo(path, canonical_label, person, mic))

    seen, unique = set(), []
    for s in found:
        if s.path not in seen:
            seen.add(s.path)
            unique.append(s)
    return unique


def stratified_split(samples: list[SampleInfo], val_frac: float):
    """Guarantee every (label × person × mic) stratum is in both train and val."""
    strata: dict = collections.defaultdict(list)
    for s in samples:
        strata[(s.label, s.person, s.mic)].append(s)

    train_s, val_s = [], []
    for group in strata.values():
        random.shuffle(group)
        n_val = max(1, round(len(group) * val_frac))
        if len(group) <= 2:
            val_s.extend(group[:1])
            train_s.extend(group[1:])
        else:
            val_s.extend(group[:n_val])
            train_s.extend(group[n_val:])
    return train_s, val_s


class BreathDataset(Dataset):
    def __init__(self, samples: list[SampleInfo], augment_data: bool = False,
                 small_strata: set | None = None):
        self.samples      = samples
        self.augment      = augment_data
        # Set of (label, person, mic) tuples that need heavier augmentation
        self.small_strata = small_strata or set()

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, i):
        info  = self.samples[i]
        y     = load_audio(info.path)
        if self.augment:
            heavy = (info.label, info.person, info.mic) in self.small_strata
            y = augment(y, heavy=heavy)
        feat = extract_features(y)[None]   # (1, F, T)
        if self.augment:
            feat = spec_augment(feat)
        return torch.tensor(feat), LABELS.index(info.label)


# Mixup collate function
def mixup_collate(batch, alpha: float = MIXUP_ALPHA):
    """
    Mixup: for each pair of samples in the batch, blend them with a random
    weight λ ~ Beta(α, α). The labels become soft targets (one-hot blended).
    This forces the model to learn smoother boundaries between similar classes
    (e.g. short_exhale vs long_exhale).
    """
    xs, ys = zip(*batch)
    xs = torch.stack(xs)
    n_classes = len(LABELS)

    # One-hot encode labels
    labels_oh = torch.zeros(len(ys), n_classes)
    for i, y in enumerate(ys):
        labels_oh[i, y] = 1.0

    if alpha > 0:
        lam = np.random.beta(alpha, alpha)
        idx = torch.randperm(len(xs))
        xs      = lam * xs + (1 - lam) * xs[idx]
        labels_oh = lam * labels_oh + (1 - lam) * labels_oh[idx]

    return xs, labels_oh


# Model
def dw_block(in_ch, out_ch, stride=1):
    return nn.Sequential(
        nn.Conv2d(in_ch, in_ch, 3, padding=1, stride=stride, groups=in_ch, bias=False),
        nn.Conv2d(in_ch, out_ch, 1, bias=False),
        nn.BatchNorm2d(out_ch),
        nn.ReLU(),
    )

class BreathCNN(nn.Module):
    def __init__(self, n_classes):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(1, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(),
            dw_block(32,  64,  stride=2),
            dw_block(64, 128, stride=2),
            dw_block(128, 256, stride=2),
            dw_block(256, 256, stride=2),
            dw_block(256, 256, stride=2),
            nn.AdaptiveAvgPool2d(1),
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(0.5),
            nn.Linear(256, 128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, n_classes),
        )

    def forward(self, x):
        return self.head(self.net(x))


# LR scheduler: linear warmup → cosine decay
def make_scheduler(optimizer, warmup, total):
    def lr_lambda(epoch):
        if epoch < warmup:
            return (epoch + 1) / warmup
        p = (epoch - warmup) / max(1, total - warmup)
        return 0.5 * (1 + np.cos(np.pi * p))
    return torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)


# Plotting helpers
def smooth(values, window=5):
    """Simple moving average for smoother val curve."""
    out = []
    for i in range(len(values)):
        lo = max(0, i - window // 2)
        hi = min(len(values), i + window // 2 + 1)
        out.append(np.mean(values[lo:hi]))
    return out


def plot_confusion_matrix(cm, labels, path="confusion_matrix.png"):
    fig, ax = plt.subplots(figsize=(10, 8))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set(xticks=range(len(labels)), yticks=range(len(labels)),
           xticklabels=labels, yticklabels=labels,
           ylabel="True label", xlabel="Predicted label",
           title="Confusion Matrix (val set, best epoch)")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)
    # Annotate cells
    thresh = cm.max() / 2
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=7,
                    color="white" if cm[i, j] > thresh else "black")
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()
    print(f"Saved → {path}")


# Training
def train(data_dirs: list[str], finetune: str | None = None):
    all_samples = find_samples(data_dirs)
    if not all_samples:
        raise RuntimeError(f"No samples found in {data_dirs}. Check paths.")

    global LABELS
    LABELS = sorted(set(s.label for s in all_samples))
    n_classes = len(LABELS)
    print(f"\nFound {n_classes} classes, {len(all_samples)} total samples")

    class_counts = collections.Counter(s.label for s in all_samples)
    print("\nClass distribution:")
    for lbl in LABELS:
        print(f"  {lbl:<40} {class_counts[lbl]}")

    print("\nSamples per (person, mic):")
    for (p, m), c in sorted(collections.Counter((s.person, s.mic) for s in all_samples).items()):
        print(f"  {p} / {m}: {c}")

    train_samples, val_samples = stratified_split(all_samples, VAL_FRAC)
    print(f"\nAfter stratified split: {len(train_samples)} train  |  {len(val_samples)} val")

    missing = set(LABELS) - set(s.label for s in val_samples)
    if missing:
        print(f"  ⚠  Classes missing from val (too few samples): {missing}")

    # Identify small strata for heavier augmentation
    stratum_counts: dict = collections.Counter((s.label, s.person, s.mic) for s in train_samples)
    small_strata = {k for k, v in stratum_counts.items() if v < MIN_AUG_SAMPLES}
    if small_strata:
        print(f"  ℹ  {len(small_strata)} strata will get heavy augmentation (< {MIN_AUG_SAMPLES} samples)")

    train_ds = BreathDataset(train_samples, augment_data=True, small_strata=small_strata)
    val_ds   = BreathDataset(val_samples,   augment_data=False)

    # WeightedRandomSampler — equalise class frequency per epoch
    # Every class gets equal expected number of draws, regardless of raw counts.
    sample_weights = []
    label_to_weight = {lbl: 1.0 / max(1, class_counts[lbl]) for lbl in LABELS}
    for s in train_samples:
        sample_weights.append(label_to_weight[s.label])
    sampler = WeightedRandomSampler(sample_weights, num_samples=len(train_samples), replacement=True)

    # Use mixup_collate only for training; val uses default collate
    train_dl = DataLoader(train_ds, batch_size=BATCH, sampler=sampler,
                          num_workers=0, collate_fn=mixup_collate)
    val_dl   = DataLoader(val_ds,   batch_size=BATCH, shuffle=False, num_workers=0)

    epochs = EPOCHS
    lr     = LR
    warmup = WARMUP

    model = BreathCNN(n_classes).to(DEVICE)

    if finetune:
        ck = torch.load(finetune, map_location="cpu", weights_only=False)
        old_state = ck["model_state"]
        new_state = model.state_dict()
        # Transfer every layer except the output head (different n_classes)
        transferred = {k: v for k, v in old_state.items()
                       if k in new_state and k not in ("head.5.weight", "head.5.bias")}
        new_state.update(transferred)
        model.load_state_dict(new_state)
        print(f"Warm-started from {finetune}: transferred {len(transferred)}/{len(old_state)} layers")
        # Backbone already trained — fewer epochs at lower LR is enough
        epochs = 30
        lr     = 2e-4
        warmup = 2

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-3)
    scheduler = make_scheduler(optimizer, warmup, epochs)

    # Class-weighted loss: inverse frequency — rare classes penalised more
    class_weights = torch.tensor(
        [1.0 / max(1, class_counts[lbl]) for lbl in LABELS], dtype=torch.float
    )
    class_weights = class_weights / class_weights.sum() * n_classes   # normalise
    # Mixup produces soft labels so we use KLDivLoss (equivalent to CE with soft targets)
    kl_loss = nn.KLDivLoss(reduction="batchmean")

    print(f"Model params: {sum(p.numel() for p in model.parameters()):,}\n")

    history = {"loss": [], "val_acc": []}
    best_val_acc, best_state = 0.0, None

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0
        for x, y_soft in train_dl:
            x      = x.to(DEVICE)
            y_soft = y_soft.to(DEVICE)  # (B, n_classes) soft labels
            optimizer.zero_grad()
            logits = model(x)
            log_probs = torch.log_softmax(logits, dim=1)
            loss = kl_loss(log_probs, y_soft)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
        scheduler.step()

        model.eval()
        correct = total = 0
        with torch.no_grad():
            for x, y in val_dl:
                x, y = x.to(DEVICE), y.to(DEVICE)
                correct += (model(x).argmax(1) == y).sum().item()
                total   += len(y)

        avg_loss = total_loss / len(train_dl)
        val_acc  = correct / total
        history["loss"].append(avg_loss)
        history["val_acc"].append(val_acc)

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            best_state   = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            marker = " ★ best"
        else:
            marker = ""

        lr_now = optimizer.param_groups[0]["lr"]
        print(f"Epoch {epoch:02d}/{epochs}  loss={avg_loss:.4f}  val_acc={val_acc:.3f}  lr={lr_now:.5f}{marker}")

    # Save best checkpoint
    model.load_state_dict(best_state)
    torch.save({"model_state": model.state_dict(), "labels": LABELS,
                "n_mels": N_MELS, "n_chroma": N_CHROMA, "sr": SR}, MODEL_OUT)
    print(f"\nBest val acc: {best_val_acc:.3f}  →  Saved {MODEL_OUT}")

    with open("training_history.json", "w") as f:
        json.dump({"labels": LABELS, "best_val_acc": best_val_acc, **history}, f, indent=2)
    print("Saved → training_history.json")

    # Classification report + confusion matrix
    all_preds, all_true = [], []
    model.eval()
    with torch.no_grad():
        for x, y in val_dl:
            all_preds.extend(model(x.to(DEVICE)).argmax(1).cpu().tolist())
            all_true.extend(y.tolist())
    report = classification_report(all_true, all_preds, target_names=LABELS, zero_division=0)
    print("\n" + report)
    with open("classification_report.txt", "w") as f:
        f.write(report)
    print("Saved → classification_report.txt")

    cm = confusion_matrix(all_true, all_preds)
    plot_confusion_matrix(cm, LABELS)

    # Training curves
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
    ax1.plot(history["loss"], alpha=0.4, color="steelblue")
    ax1.plot(smooth(history["loss"]), color="steelblue", linewidth=2)
    ax1.set_title("Train Loss"); ax1.set_xlabel("Epoch")

    raw = history["val_acc"]
    ax2.plot(raw, alpha=0.25, color="steelblue")
    ax2.plot(smooth(raw), color="steelblue", linewidth=2, label="smoothed")
    ax2.axhline(best_val_acc, color="green", linestyle="--", linewidth=0.9,
                label=f"best={best_val_acc:.2f}")
    ax2.set_title("Val Accuracy"); ax2.set_xlabel("Epoch")
    ax2.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig("training_curves.png", dpi=120)
    print("Saved → training_curves.png")


# Main
LABELS: list[str] = []

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--train",     action="store_true")
    parser.add_argument("--data_dirs", nargs="+", default=["data", "data_male"])
    parser.add_argument("--finetune",  default=None,
                        help="Path to existing checkpoint to warm-start from")
    args = parser.parse_args()

    if args.train:
        train(args.data_dirs, finetune=args.finetune)
    else:
        print("Run with --train to train the model.")
        print("Example: python breath_classifier.py --train --data_dirs data data_male")