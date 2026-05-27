"""
Breath Pattern Classifier  (demo version)
------------------------------------------
Trains only the final demo classes:
    short_inhale, long_inhale, short_exhale, long_exhale, two_short_exhales

Main changes:
  - ignores the old combo breath folders
  - handles folder name variants / typos in the dataset
  - crops around the active breath before training, same as live mode
  - less aggressive augmentation; basically no mixup, no pitch shifting, mild augmentation only
  - saves duration thresholds for short vs long breathing
    --> we were not using duration to detect short vs long before, but it helps a lot with the new dataset and is cheap to compute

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

# Config
SR        = 16_000
N_MELS    = 48
N_MFCC    = 13
TARGET_S  = 3.0
EPOCHS    = 45
PATIENCE  = 10
BATCH     = 32
LR        = 7e-4
MODEL_OUT = "breath_model.pt"
VAL_FRAC  = 0.2
DEVICE    = "mps" if torch.backends.mps.is_available() else "cpu"

# Fixed order keeps the model output predictable
FINAL_LABELS = [
    "short_inhale",
    "long_inhale",
    "short_exhale",
    "long_exhale",
    "two_short_exhales",
]

# Folder-name -> final label.  Everything not listed here is ignored.
LABEL_MAP = {
    "short_inhale":       "short_inhale",
    "long_inhale":        "long_inhale",
    "short_exhale":       "short_exhale",
    "long_exhale":        "long_exhale",
    "long _exhale":       "long_exhale",       # typo in male1
    "two_short_exhales":  "two_short_exhales",
    "two_short_exhale":   "two_short_exhales", # singular variant
    "short_two_exhales":  "two_short_exhales", # Female4 variant
}

AUDIO_EXTS = {".mp3", ".aac", ".wav", ".m4a"}
_CACHE_DIR = ".audio_cache"
_audio_cache: dict[str, str] = {}


# ── Audio helpers ─────────────────────────────────────────────────────────────
def _ensure_converted(path: str) -> str:
    """Convert mp3/aac/m4a once because librosa can be fussy on some systems."""
    if path.lower().endswith(".wav"):
        return path

    if path in _audio_cache:
        return _audio_cache[path]

    os.makedirs(_CACHE_DIR, exist_ok=True)
    safe_name = path.replace(os.sep, "_").replace("/", "_").lstrip("_") + ".wav"
    cache_path = os.path.join(_CACHE_DIR, safe_name)

    if not os.path.exists(cache_path):
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "ffmpeg not found. Install it first, e.g. brew install ffmpeg"
            )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", path,
             "-ar", str(SR), "-ac", "1", cache_path],
            check=True
        )

    _audio_cache[path] = cache_path
    return cache_path


def load_audio_full(path: str) -> np.ndarray:
    wav_path = _ensure_converted(path)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        y, _ = librosa.load(wav_path, sr=SR, mono=True)
    if len(y) == 0:
        y = np.zeros(int(TARGET_S * SR), dtype=np.float32)
    return y.astype(np.float32)


def rms(y: np.ndarray) -> float:
    return float(np.sqrt(np.mean(y ** 2) + 1e-12))


def fit_to_length(y: np.ndarray, target_len: int) -> np.ndarray:
    if len(y) > target_len:
        mid = len(y) // 2
        half = target_len // 2
        start = max(0, mid - half)
        y = y[start:start + target_len]
    if len(y) < target_len:
        left = (target_len - len(y)) // 2
        right = target_len - len(y) - left
        y = np.pad(y, (left, right))
    return y[:target_len].astype(np.float32)


def active_region(y: np.ndarray, sr: int = SR, silence_threshold: float = 0.0015):
    """Find the first and last active frame.  This keeps double exhales together."""
    frame = max(1, int(0.04 * sr))
    hop   = max(1, int(0.01 * sr))

    env, starts = [], []
    for start in range(0, max(1, len(y) - frame + 1), hop):
        env.append(rms(y[start:start + frame]))
        starts.append(start)

    env = np.array(env, dtype=np.float32)
    if len(env) == 0:
        return None

    peak = float(np.max(env))
    noise = float(np.percentile(env, 20))
    gate = max(silence_threshold, noise * 3.0, peak * 0.10)

    active = np.where(env > gate)[0]
    if len(active) == 0 or peak < silence_threshold:
        return None

    start = starts[int(active[0])]
    end = starts[int(active[-1])] + frame

    pad = int(0.15 * sr)
    start = max(0, start - pad)
    end = min(len(y), end + pad)

    if end - start < int(0.12 * sr):
        return None

    return start, end, gate


def noise_gate(y: np.ndarray, sr: int, gate: float) -> np.ndarray:
    frame = max(1, int(0.03 * sr))
    hop   = max(1, int(0.01 * sr))
    mask = np.zeros(len(y), dtype=np.float32)

    for start in range(0, max(1, len(y) - frame + 1), hop):
        end = min(len(y), start + frame)
        if rms(y[start:end]) > gate * 0.70:
            mask[start:end] = 1.0

    smooth = max(1, int(0.05 * sr))
    mask = np.convolve(mask, np.ones(smooth) / smooth, mode="same")
    mask = np.clip(mask, 0.0, 1.0)
    return y * (0.08 + 0.92 * mask)


def count_energy_peaks(y: np.ndarray, sr: int = SR) -> int:
    """Simple double-exhale helper: count separate loud blobs in the envelope."""
    if len(y) < int(0.10 * sr):
        return 0

    frame = max(1, int(0.04 * sr))
    hop   = max(1, int(0.02 * sr))
    env = []
    for start in range(0, max(1, len(y) - frame + 1), hop):
        env.append(rms(y[start:start + frame]))
    env = np.array(env, dtype=np.float32)

    if len(env) == 0 or float(np.max(env)) < 1e-5:
        return 0

    # Smooth a little so rough breath noise does not create fake peaks.
    win = max(1, int(0.08 / (hop / sr)))
    env = np.convolve(env, np.ones(win) / win, mode="same")
    thresh = max(float(np.percentile(env, 65)), float(np.max(env)) * 0.35)
    active = env > thresh

    segments = []
    i = 0
    while i < len(active):
        if not active[i]:
            i += 1
            continue
        j = i
        while j < len(active) and active[j]:
            j += 1
        segments.append([i, j])
        i = j

    # Merge tiny gaps inside one breath, but keep the gap between two short exhales.
    merged = []
    min_gap_frames = max(1, int(0.10 / (hop / sr)))
    for seg in segments:
        if not merged or seg[0] - merged[-1][1] > min_gap_frames:
            merged.append(seg)
        else:
            merged[-1][1] = seg[1]

    min_len_frames = max(1, int(0.05 / (hop / sr)))
    merged = [s for s in merged if s[1] - s[0] >= min_len_frames]
    return len(merged)


def prepare_clip(y: np.ndarray, sr: int = SR, target_s: float = TARGET_S,
                 silence_threshold: float = 0.0015, return_info: bool = False):
    """Shared train/live preprocessing so the model sees the same kind of clip."""
    target_len = int(target_s * sr)
    y = y.astype(np.float32)
    y = y - float(np.mean(y))

    found = active_region(y, sr, silence_threshold)
    if found is None:
        clip = fit_to_length(y, target_len)
        info = {"active_duration": min(len(y) / sr, target_s), "peak_count": 0, "gate": silence_threshold}
    else:
        start, end, gate = found
        clip = y[start:end]
        active_duration = (end - start) / sr
        peak_count = count_energy_peaks(clip, sr)
        clip = noise_gate(clip, sr, gate)

        peak = float(np.max(np.abs(clip)))
        if peak > 1e-5:
            clip = clip / peak * 0.9

        clip = fit_to_length(clip, target_len)
        info = {"active_duration": active_duration, "peak_count": peak_count, "gate": gate}

    clip = clip.astype(np.float32)
    return (clip, info) if return_info else clip


# ── Augmentation ──────────────────────────────────────────────────────────────
def _time_shift(y: np.ndarray, max_shift_s: float = 0.12) -> np.ndarray:
    shift = int(random.uniform(-max_shift_s, max_shift_s) * SR)
    out = np.zeros_like(y)
    if shift > 0:
        out[shift:] = y[:-shift]
    elif shift < 0:
        out[:shift] = y[-shift:]
    else:
        out = y.copy()
    return out


def _random_silence(y: np.ndarray, max_s: float = 0.08) -> np.ndarray:
    length = int(random.uniform(0.02, max_s) * SR)
    if length <= 0 or len(y) <= length:
        return y
    start = random.randint(0, len(y) - length)
    y = y.copy()
    y[start:start + length] *= random.uniform(0.0, 0.25)
    return y


def augment(y: np.ndarray, heavy: bool = False) -> np.ndarray:
    """Mild augmentation only. Pitch shift/mixup are avoided for this demo."""
    p = 0.75 if heavy else 0.55
    y = y.copy()

    if random.random() < p:
        y = y * random.uniform(0.75, 1.25)
    if random.random() < p:
        y = y + random.uniform(0.001, 0.008) * np.random.randn(len(y)).astype(np.float32)
    if random.random() < p:
        y = _time_shift(y, max_shift_s=0.12)
    if random.random() < p * 0.35:
        y = _random_silence(y, max_s=0.08)

    # Tiny stretch is OK, but do not blur short vs long too much.
    if random.random() < 0.20:
        rate = random.uniform(0.97, 1.03)
        y = librosa.effects.time_stretch(y, rate=rate)

    y = fit_to_length(y, int(TARGET_S * SR))
    return y.astype(np.float32)


def spec_augment(feat: np.ndarray, freq_mask_max: int = 6, time_mask_max: int = 12) -> np.ndarray:
    feat = feat.copy()
    _, F, T = feat.shape
    if random.random() < 0.5:
        f = random.randint(0, min(freq_mask_max, max(1, F // 5)))
        if f > 0:
            f0 = random.randint(0, max(0, F - f))
            feat[0, f0:f0 + f, :] = 0
    if random.random() < 0.5:
        t = random.randint(0, min(time_mask_max, max(1, T // 5)))
        if t > 0:
            t0 = random.randint(0, max(0, T - t))
            feat[0, :, t0:t0 + t] = 0
    return feat


# ── Feature extraction ────────────────────────────────────────────────────────
def _resize_feature(feat: np.ndarray, T: int) -> np.ndarray:
    if feat.shape[1] == T:
        return feat
    x_old = np.linspace(0, 1, feat.shape[1])
    x_new = np.linspace(0, 1, T)
    return np.vstack([np.interp(x_new, x_old, row) for row in feat])


def extract_features(y: np.ndarray) -> np.ndarray:
    """Log-mel + MFCC + deltas + RMS/ZCR. Simple and fast enough for M1 Air."""
    hop = 256
    log_mel = librosa.power_to_db(
        librosa.feature.melspectrogram(y=y, sr=SR, n_mels=N_MELS, n_fft=512, hop_length=hop),
        ref=np.max
    )
    mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=N_MFCC, hop_length=hop)
    delta_mfcc = librosa.feature.delta(mfcc)

    T = log_mel.shape[1]
    mfcc = _resize_feature(mfcc, T)
    delta_mfcc = _resize_feature(delta_mfcc, T)

    zcr = librosa.feature.zero_crossing_rate(y, hop_length=hop)
    zcr = _resize_feature(zcr, T)
    rms_feat = librosa.feature.rms(y=y, hop_length=hop)
    rms_feat = _resize_feature(rms_feat, T)

    feat = np.vstack([log_mel, mfcc, delta_mfcc, zcr, rms_feat])
    feat = (feat - feat.mean(axis=1, keepdims=True)) / (feat.std(axis=1, keepdims=True) + 1e-8)
    feat = np.nan_to_num(feat, nan=0.0, posinf=0.0, neginf=0.0)
    return feat.astype(np.float32)


# ── Dataset scanning ──────────────────────────────────────────────────────────
SampleInfo = collections.namedtuple("SampleInfo", ["path", "label", "person", "mic"])


def _person_mic_from_path(path: str, label_folder: str):
    parts = path.replace("\\", "/").split("/")
    try:
        li = len(parts) - 1 - parts[::-1].index(label_folder)
    except ValueError:
        return "unknown", "unknown"

    parent = parts[li - 1] if li >= 1 else "unknown"
    grand  = parts[li - 2] if li >= 2 else "unknown"

    # Sometimes the structure is person/mic/label, sometimes person/label.
    if parent.lower().startswith("mic"):
        return grand, parent
    return parent, "unknown_mic"


def find_samples(data_dirs: list[str]) -> list[SampleInfo]:
    found = []
    for data_dir in data_dirs:
        if not os.path.isdir(data_dir):
            print(f"  ⚠ missing data dir: {data_dir}")
            continue

        for dirpath, _, filenames in os.walk(data_dir):
            parts = dirpath.replace("\\", "/").split("/")
            if "Template" in parts:
                continue

            folder = os.path.basename(dirpath)
            if folder not in LABEL_MAP:
                continue

            label = LABEL_MAP[folder]
            person, mic = _person_mic_from_path(dirpath, folder)
            for name in filenames:
                ext = os.path.splitext(name)[1].lower()
                if ext in AUDIO_EXTS:
                    found.append(SampleInfo(os.path.join(dirpath, name), label, person, mic))

    seen, unique = set(), []
    for s in found:
        if s.path not in seen:
            seen.add(s.path)
            unique.append(s)
    return unique


def stratified_split(samples: list[SampleInfo], val_frac: float):
    """Split within each label/person/mic when possible."""
    strata = collections.defaultdict(list)
    for s in samples:
        strata[(s.label, s.person, s.mic)].append(s)

    train_s, val_s = [], []
    for group in strata.values():
        random.shuffle(group)
        if len(group) < 3:
            train_s.extend(group)
            continue
        n_val = max(1, round(len(group) * val_frac))
        val_s.extend(group[:n_val])
        train_s.extend(group[n_val:])

    # Make sure each class has at least one validation example if possible.
    for lbl in FINAL_LABELS:
        if any(s.label == lbl for s in val_s):
            continue
        candidates = [i for i, s in enumerate(train_s) if s.label == lbl]
        if len(candidates) > 1:
            val_s.append(train_s.pop(candidates[0]))

    return train_s, val_s


class BreathDataset(Dataset):
    def __init__(self, samples: list[SampleInfo], augment_data: bool = False,
                 small_labels: set[str] | None = None, preload: bool = True):
        self.samples = samples
        self.augment = augment_data
        self.small_labels = small_labels or set()
        self.preload = preload
        self.cache = []

        if preload:
            for s in samples:
                y = load_audio_full(s.path)
                clip, info = prepare_clip(y, SR, TARGET_S, return_info=True)
                self.cache.append((clip, info))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, i):
        info = self.samples[i]
        if self.preload:
            y = self.cache[i][0].copy()
        else:
            y = prepare_clip(load_audio_full(info.path), SR, TARGET_S)

        if self.augment:
            y = augment(y, heavy=info.label in self.small_labels)

        feat = extract_features(y)[None]  # (1, F, T)
        if self.augment:
            feat = spec_augment(feat)

        return torch.tensor(feat), FINAL_LABELS.index(info.label)


# ── Model ────────────────────────────────────────────────────────────────────
def conv_block(in_ch, out_ch, stride=1):
    return nn.Sequential(
        nn.Conv2d(in_ch, out_ch, 3, padding=1, stride=stride, bias=False),
        nn.BatchNorm2d(out_ch),
        nn.ReLU(),
    )


class BreathCNN(nn.Module):
    def __init__(self, n_classes):
        super().__init__()
        self.net = nn.Sequential(
            conv_block(1, 24),
            conv_block(24, 48, stride=2),
            conv_block(48, 96, stride=2),
            conv_block(96, 128, stride=2),
            conv_block(128, 128, stride=2),
            nn.AdaptiveAvgPool2d(1),
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(0.35),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.20),
            nn.Linear(64, n_classes),
        )

    def forward(self, x):
        return self.head(self.net(x))


def make_scheduler(optimizer, warmup, total):
    def lr_lambda(epoch):
        if epoch < warmup:
            return (epoch + 1) / max(1, warmup)
        p = (epoch - warmup) / max(1, total - warmup)
        return 0.5 * (1 + np.cos(np.pi * p))
    return torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)


# ── Reporting helpers ────────────────────────────────────────────────────────
def smooth(values, window=5):
    out = []
    for i in range(len(values)):
        lo = max(0, i - window // 2)
        hi = min(len(values), i + window // 2 + 1)
        out.append(float(np.mean(values[lo:hi])))
    return out


def plot_confusion_matrix(cm, labels, path="confusion_matrix.png"):
    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set(xticks=range(len(labels)), yticks=range(len(labels)),
           xticklabels=labels, yticklabels=labels,
           ylabel="True label", xlabel="Predicted label",
           title="Confusion Matrix")
    plt.setp(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)

    thresh = cm.max() / 2 if cm.max() > 0 else 0
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8,
                    color="white" if cm[i, j] > thresh else "black")
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()
    print(f"Saved → {path}")


def estimate_duration_thresholds(samples: list[SampleInfo]):
    durations = collections.defaultdict(list)
    peaks = collections.defaultdict(list)

    print("\nEstimating active breath durations...")
    for s in samples:
        y = load_audio_full(s.path)
        _, info = prepare_clip(y, SR, TARGET_S, return_info=True)
        durations[s.label].append(float(info["active_duration"]))
        peaks[s.label].append(int(info["peak_count"]))

    def midpoint(short_lbl, long_lbl, default):
        if durations[short_lbl] and durations[long_lbl]:
            short_med = float(np.median(durations[short_lbl]))
            long_med = float(np.median(durations[long_lbl]))
            if long_med > short_med:
                return round((short_med + long_med) / 2, 3)
        return default

    thresholds = {
        "inhale": midpoint("short_inhale", "long_inhale", 0.75),
        "exhale": midpoint("short_exhale", "long_exhale", 0.75),
    }

    for lbl in FINAL_LABELS:
        if durations[lbl]:
            print(f"  {lbl:<20} median duration={np.median(durations[lbl]):.2f}s"
                  f"  median peaks={np.median(peaks[lbl]):.0f}")
    print(f"  duration thresholds: {thresholds}")
    return thresholds


def train(data_dirs: list[str], model_out: str = MODEL_OUT, seed: int = 7):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    print(f"Device: {DEVICE}")
    all_samples = find_samples(data_dirs)
    if not all_samples:
        raise RuntimeError(f"No samples found in {data_dirs}. Check your paths and folder names.")

    counts = collections.Counter(s.label for s in all_samples)
    missing = [lbl for lbl in FINAL_LABELS if counts[lbl] == 0]
    if missing:
        raise RuntimeError(f"Missing samples for these final labels: {missing}")

    print(f"\nFound {len(all_samples)} usable samples for {len(FINAL_LABELS)} classes")
    print("\nClass distribution:")
    for lbl in FINAL_LABELS:
        print(f"  {lbl:<20} {counts[lbl]}")

    print("\nSamples per person/mic:")
    for (p, m), c in sorted(collections.Counter((s.person, s.mic) for s in all_samples).items()):
        print(f"  {p} / {m}: {c}")

    duration_thresholds = estimate_duration_thresholds(all_samples)

    train_samples, val_samples = stratified_split(all_samples, VAL_FRAC)
    print(f"\nAfter split: {len(train_samples)} train | {len(val_samples)} val")

    train_counts = collections.Counter(s.label for s in train_samples)
    small_labels = {lbl for lbl, c in train_counts.items() if c < 12}
    if small_labels:
        print(f"  Small classes get slightly heavier augmentation: {sorted(small_labels)}")

    print("\nPreloading clips...")
    train_ds = BreathDataset(train_samples, augment_data=True, small_labels=small_labels, preload=True)
    val_ds   = BreathDataset(val_samples, augment_data=False, preload=True)

    sample_weights = [1.0 / max(1, train_counts[s.label]) for s in train_samples]
    sampler = WeightedRandomSampler(sample_weights, num_samples=len(train_samples), replacement=True)

    train_dl = DataLoader(train_ds, batch_size=BATCH, sampler=sampler, num_workers=0)
    val_dl   = DataLoader(val_ds, batch_size=BATCH, shuffle=False, num_workers=0)

    model = BreathCNN(n_classes=len(FINAL_LABELS)).to(DEVICE)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-3)
    scheduler = make_scheduler(optimizer, warmup=4, total=EPOCHS)

    # Class weights help, but sqrt keeps them from becoming too extreme.
    weights = torch.tensor(
        [1.0 / np.sqrt(max(1, train_counts[lbl])) for lbl in FINAL_LABELS],
        dtype=torch.float32
    )
    weights = weights / weights.mean()
    criterion = nn.CrossEntropyLoss(weight=weights.to(DEVICE), label_smoothing=0.05)

    print(f"Model params: {sum(p.numel() for p in model.parameters()):,}\n")

    history = {"loss": [], "val_acc": []}
    best_val_acc = 0.0
    best_state = None
    bad_epochs = 0

    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        for x, y in train_dl:
            x, y = x.to(DEVICE), y.to(DEVICE)
            optimizer.zero_grad()
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
        scheduler.step()

        model.eval()
        correct = total = 0
        with torch.no_grad():
            for x, y in val_dl:
                x, y = x.to(DEVICE), y.to(DEVICE)
                pred = model(x).argmax(1)
                correct += int((pred == y).sum().item())
                total += len(y)

        avg_loss = total_loss / max(1, len(train_dl))
        val_acc = correct / max(1, total)
        history["loss"].append(avg_loss)
        history["val_acc"].append(val_acc)

        marker = ""
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            bad_epochs = 0
            marker = " ★ best"
        else:
            bad_epochs += 1

        lr_now = optimizer.param_groups[0]["lr"]
        print(f"Epoch {epoch:02d}/{EPOCHS}  loss={avg_loss:.4f}  val_acc={val_acc:.3f}  lr={lr_now:.5f}{marker}")

        if bad_epochs >= PATIENCE and epoch >= 18:
            print(f"Early stopping after {PATIENCE} epochs without improvement.")
            break

    if best_state is None:
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    checkpoint = {
        "model_state": model.state_dict(),
        "labels": FINAL_LABELS,
        "sr": SR,
        "target_s": TARGET_S,
        "n_mels": N_MELS,
        "n_mfcc": N_MFCC,
        "duration_thresholds": duration_thresholds,
        "feature_version": "logmel_mfcc_delta_rms_zcr_v1",
    }
    torch.save(checkpoint, model_out)
    print(f"\nBest val acc: {best_val_acc:.3f} → Saved {model_out}")

    with open("training_history.json", "w") as f:
        json.dump({"labels": FINAL_LABELS, "best_val_acc": best_val_acc,
                   "duration_thresholds": duration_thresholds, **history}, f, indent=2)
    print("Saved → training_history.json")

    all_preds, all_true = [], []
    model.eval()
    with torch.no_grad():
        for x, y in val_dl:
            preds = model(x.to(DEVICE)).argmax(1).cpu().tolist()
            all_preds.extend(preds)
            all_true.extend(y.tolist())

    report = classification_report(all_true, all_preds, labels=list(range(len(FINAL_LABELS))),
                                   target_names=FINAL_LABELS, zero_division=0)
    print("\n" + report)
    with open("classification_report.txt", "w") as f:
        f.write(report)
    print("Saved → classification_report.txt")

    cm = confusion_matrix(all_true, all_preds, labels=list(range(len(FINAL_LABELS))))
    plot_confusion_matrix(cm, FINAL_LABELS)

    plt.figure(figsize=(8, 4))
    plt.plot(history["loss"], alpha=0.35, label="loss raw")
    plt.plot(smooth(history["loss"]), label="loss smoothed")
    plt.plot(history["val_acc"], alpha=0.35, label="val acc raw")
    plt.plot(smooth(history["val_acc"]), label="val acc smoothed")
    plt.title("Training curves")
    plt.xlabel("Epoch")
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig("training_curves.png", dpi=120)
    print("Saved → training_curves.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--data_dirs", nargs="+", default=["data", "data_male"])
    parser.add_argument("--model_out", default=MODEL_OUT)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    if args.train:
        train(args.data_dirs, model_out=args.model_out, seed=args.seed)
    else:
        print("Run with --train to train the model.")
        print("Example: python breath_classifier_updated.py --train --data_dirs data data_male")
