"""
Live Breath Pattern Predictor
------------------------------
Loads a trained breath_model.pt and listens to the microphone in real time,
printing the predicted breath pattern and confidence every ~1 second.

Requirements:
    pip install sounddevice
    (breath_classifier.py must be in the same directory)

Usage:
    python live_predict.py
    python live_predict.py --model breath_model.pt --window 2.0 --silence 0.002
"""

import argparse, time, sys, os
import numpy as np
import torch
import sounddevice as sd

# Import model + feature extraction directly from the classifier so there's
# never a mismatch between the two files — architecture changes in one place only.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from breath_classifier import BreathCNN, extract_features

# ── Silence detection ─────────────────────────────────────────────────────────
def is_silent(y: np.ndarray, threshold: float) -> bool:
    return float(np.sqrt(np.mean(y ** 2))) < threshold


# ── Terminal display ──────────────────────────────────────────────────────────
RESET = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"

# Assign a colour to each label at runtime based on its index
_COLOUR_POOL = ["\033[96m", "\033[94m", "\033[93m", "\033[91m",
                "\033[95m", "\033[35m", "\033[33m", "\033[92m",
                "\033[36m", "\033[32m"]

def make_colour_map(labels: list[str]) -> dict[str, str]:
    return {lbl: _COLOUR_POOL[i % len(_COLOUR_POOL)] for i, lbl in enumerate(labels)}


def conf_bar(conf: float, width: int = 20) -> str:
    filled = int(conf * width)
    return f"[{'█' * filled}{'░' * (width - filled)}] {conf:.0%}"


def print_prediction(label: str, confidence: float, top3: list[tuple[str, float]],
                     colour_map: dict[str, str]):
    colour = colour_map.get(label, "")
    print(f"\n{BOLD}{colour}▶  {label.replace('_', ' ').upper()}{RESET}  {conf_bar(confidence)}")
    print(f"{DIM}   Top 3:")
    for lbl, conf in top3:
        c = colour_map.get(lbl, "")
        print(f"   {c}{lbl:<40}{RESET}  {conf:.1%}")
    print(f"{DIM}{'─' * 60}{RESET}", end="", flush=True)


# ── Main loop ─────────────────────────────────────────────────────────────────
def run(model_path: str, window_s: float, silence_threshold: float):
    checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
    labels   = checkpoint["labels"]
    sr       = checkpoint["sr"]
    n_mels   = checkpoint["n_mels"]
    n_chroma = checkpoint["n_chroma"]

    device = "mps" if torch.backends.mps.is_available() else "cpu"

    # Build model with the exact same n_classes as the checkpoint
    model = BreathCNN(n_classes=len(labels)).to(device)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()

    colour_map = make_colour_map(labels)
    target_len = int(3.0 * sr)          # must match TARGET_S used during training
    n_buffer   = int(window_s * sr)
    ring_buf   = np.zeros(max(n_buffer, target_len), dtype=np.float32)
    CHUNK      = int(0.1 * sr)          # 100 ms chunks from mic

    print(f"\n{BOLD}Breath Pattern Classifier — Live Mode{RESET}")
    print(f"Model : {model_path}")
    print(f"Classes ({len(labels)}): {', '.join(labels)}")
    print(f"Window: {window_s}s  |  SR: {sr} Hz  |  Device: {device}")
    print(f"Listening... (Ctrl+C to stop)\n{'─' * 60}")

    # End-of-breath detection state
    in_breath      = False
    breath_start   = 0.0
    silent_chunks  = 0
    SILENCE_CONFIRM = 3   # 3 × 100 ms = 300 ms of silence confirms the breath ended

    try:
        with sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=CHUNK) as stream:
            while True:
                chunk, _ = stream.read(CHUNK)
                chunk = chunk[:, 0]  # stereo -> mono

                # Shift ring buffer left, append new chunk at the right
                ring_buf = np.roll(ring_buf, -len(chunk))
                ring_buf[-len(chunk):] = chunk

                if is_silent(chunk, silence_threshold):
                    silent_chunks += 1
                else:
                    silent_chunks = 0
                    if not in_breath:
                        in_breath    = True
                        breath_start = time.time()

                # Status line while breathing
                if in_breath and silent_chunks < SILENCE_CONFIRM:
                    print(f"\r\033[K{DIM}  [breathing...]{RESET}", end="", flush=True)
                    continue

                # Breath just ended: silence confirmed for SILENCE_CONFIRM chunks
                if in_breath and silent_chunks == SILENCE_CONFIRM:
                    in_breath = False
                    breath_duration = time.time() - breath_start

                    if breath_duration < 0.15:   # too short — noise spike, ignore
                        print(f"\r\033[K{DIM}  [noise]{RESET}", end="", flush=True)
                        continue

                    # Pad or trim ring buffer to exactly target_len
                    y = ring_buf.copy()
                    if len(y) < target_len:
                        y = np.pad(y, (0, target_len - len(y)))
                    else:
                        y = y[:target_len]

                    feat = extract_features(y)[None][None]   # (1, 1, n_feats, T)
                    x    = torch.tensor(feat).to(device)

                    with torch.no_grad():
                        probs = torch.softmax(model(x)[0], dim=0).cpu().numpy()

                    top3_idx = probs.argsort()[::-1][:3]
                    top3     = [(labels[i], float(probs[i])) for i in top3_idx]

                    if probs[top3_idx[0]] > 0.70:
                        print_prediction(top3[0][0], top3[0][1], top3, colour_map)
                    else:
                        best = top3[0]
                        print(
                            f"\r\033[K{DIM}  [uncertain: {best[0]} {best[1]:.0%}]{RESET}",
                            end="", flush=True,
                        )

                else:
                    print(f"\r\033[K{DIM}  [silence]{RESET}", end="", flush=True)

    except KeyboardInterrupt:
        print(f"\n\n{BOLD}Stopped.{RESET}")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",   default="breath_model.pt")
    parser.add_argument("--window",  type=float, default=2.0,
                        help="Mic ring-buffer window in seconds")
    parser.add_argument("--silence", type=float, default=0.002,
                        help="RMS silence threshold (lower = more sensitive)")
    args = parser.parse_args()
    run(args.model, args.window, args.silence)
