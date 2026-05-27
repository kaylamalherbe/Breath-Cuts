"""
Live Breath Pattern Predictor  (demo version)
---------------------------------------------
Loads breath_model.pt and predicts the five final demo classes:
    short_inhale, long_inhale, short_exhale, long_exhale, two_short_exhales

Main changes:
  - short quiet background noise calibration on script startup
  - same clipping/preprocessing as training
  - averages a few shifted predictions
  - uses duration to split short vs long
  - uses envelope peaks to help detect two_short_exhales

Usage:
    python live_predict_event.py --model breath_model.pt
"""

import argparse, os, sys
from collections import deque
import numpy as np
import torch
import sounddevice as sd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from breath_classifier import BreathCNN, extract_features, prepare_clip, count_energy_peaks, rms


RESET = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"
_COLOUR_POOL = ["\033[96m", "\033[94m", "\033[93m", "\033[91m", "\033[95m", "\033[92m"]


def softmax_temp(logits: np.ndarray, temp: float) -> np.ndarray:
    logits = logits / max(temp, 1e-6)
    logits = logits - float(np.max(logits))
    exp = np.exp(logits)
    return exp / np.sum(exp)


def make_colour_map(labels: list[str]) -> dict[str, str]:
    return {lbl: _COLOUR_POOL[i % len(_COLOUR_POOL)] for i, lbl in enumerate(labels)}


def conf_bar(conf: float, width: int = 20) -> str:
    conf = float(np.clip(conf, 0.0, 1.0))
    filled = int(conf * width)
    return f"[{'█' * filled}{'░' * (width - filled)}] {conf:.0%}"


def print_prediction(label: str, confidence: float, top3: list[tuple[str, float]],
                     colour_map: dict[str, str], duration: float, peaks: int, note: str = ""):
    colour = colour_map.get(label, "")
    title = label.replace("_", " ").upper()
    print(f"\n{BOLD}{colour}▶  {title}{RESET}  {conf_bar(confidence)}")
    print(f"{DIM}   duration={duration:.2f}s  peaks={peaks}  {note}{RESET}")
    print(f"{DIM}   Model top 3:{RESET}")
    for lbl, conf in top3:
        c = colour_map.get(lbl, "")
        print(f"   {c}{lbl:<22}{RESET}  {conf:.1%}")
    print(f"{DIM}{'─' * 60}{RESET}", end="", flush=True)


def shift_clip(y: np.ndarray, shift: int) -> np.ndarray:
    out = np.zeros_like(y)
    if shift > 0:
        out[shift:] = y[:-shift]
    elif shift < 0:
        out[:shift] = y[-shift:]
    else:
        out = y.copy()
    return out.astype(np.float32)


def classify_clip(model, labels, clip: np.ndarray, device: str, temperature: float, sr: int):
    """Average a few tiny shifts so one bad crop does not dominate."""
    shifts = [0, int(0.06 * sr), -int(0.06 * sr)]
    probs_all = []

    with torch.no_grad():
        for sh in shifts:
            c = shift_clip(clip, sh)
            feat = extract_features(c)[None][None]
            x = torch.tensor(feat).to(device)
            logits = model(x)[0].cpu().numpy()
            probs_all.append(softmax_temp(logits, temperature))

    probs = np.mean(np.stack(probs_all), axis=0)
    top_idx = probs.argsort()[::-1]
    top3 = [(labels[i], float(probs[i])) for i in top_idx[:3]]
    return probs, top3


def calibrate_noise(stream, sr: int, chunk: int, seconds: float, fallback: float):
    print(f"{DIM}Calibrating room noise... stay quiet for {seconds:.1f}s{RESET}")
    levels = []
    n_chunks = max(1, int(seconds / (chunk / sr)))
    for _ in range(n_chunks):
        data, _ = stream.read(chunk)
        y = data[:, 0].astype(np.float32)
        y = y - float(np.mean(y))
        levels.append(rms(y))
    if not levels:
        return fallback
    # A high percentile is safer than the mean because it gives some headroom.
    return max(fallback, float(np.percentile(levels, 75)))


def label_prob(probs: np.ndarray, labels: list[str], label: str) -> float:
    return float(probs[labels.index(label)]) if label in labels else 0.0


def apply_demo_rules(probs: np.ndarray, labels: list[str], duration: float, peaks: int,
                     thresholds: dict, double_min_prob: float, use_rules: bool = True):
    """Hybrid logic: CNN for direction/event, simple rules for short vs long."""
    top_i = int(np.argmax(probs))
    top_label = labels[top_i]
    top_conf = float(probs[top_i])

    if not use_rules:
        return top_label, top_conf, "cnn only"

    p_short_in = label_prob(probs, labels, "short_inhale")
    p_long_in  = label_prob(probs, labels, "long_inhale")
    p_short_ex = label_prob(probs, labels, "short_exhale")
    p_long_ex  = label_prob(probs, labels, "long_exhale")
    p_two      = label_prob(probs, labels, "two_short_exhales")

    inhale_prob = p_short_in + p_long_in
    exhale_prob = p_short_ex + p_long_ex + p_two

    # Double exhale: need two energy peaks and at least some model support.
    if peaks >= 2 and exhale_prob >= inhale_prob * 0.90 and p_two >= double_min_prob:
        return "two_short_exhales", max(p_two, exhale_prob * 0.85), "rule: two peaks"

    # If the CNN is very sure it is two exhales, trust it even if peak counting missed one.
    if top_label == "two_short_exhales" and top_conf >= 0.70:
        return "two_short_exhales", top_conf, "rule: model strong"

    if inhale_prob > exhale_prob:
        th = float(thresholds.get("inhale", 0.75))
        label = "long_inhale" if duration >= th else "short_inhale"
        return label, max(label_prob(probs, labels, label), inhale_prob * 0.85), f"rule: inhale threshold {th:.2f}s"

    th = float(thresholds.get("exhale", 0.75))
    label = "long_exhale" if duration >= th else "short_exhale"
    return label, max(label_prob(probs, labels, label), exhale_prob * 0.85), f"rule: exhale threshold {th:.2f}s"


def run(model_path: str, silence_threshold: float, confidence_threshold: float,
        margin_threshold: float, temperature: float, start_mult: float, stop_mult: float,
        end_silence_s: float, min_breath_s: float, max_breath_s: float,
        calibration_s: float, show_low: bool, no_rules: bool,
        inhale_threshold: float | None, exhale_threshold: float | None,
        double_min_prob: float):

    checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
    labels = checkpoint["labels"]
    sr = int(checkpoint.get("sr", 16_000))
    target_s = float(checkpoint.get("target_s", 3.0))
    thresholds = dict(checkpoint.get("duration_thresholds", {"inhale": 0.75, "exhale": 0.75}))

    if inhale_threshold is not None:
        thresholds["inhale"] = inhale_threshold
    if exhale_threshold is not None:
        thresholds["exhale"] = exhale_threshold

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = BreathCNN(n_classes=len(labels)).to(device)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()

    colour_map = make_colour_map(labels)
    target_len = int(target_s * sr)
    CHUNK = int(0.05 * sr)
    chunk_s = CHUNK / sr

    pre_roll = deque(maxlen=max(1, int(0.25 / chunk_s)))
    breath_chunks = []
    in_breath = False
    active_count = 0
    silent_count = 0
    printed_waiting = False
    noise_floor = silence_threshold

    print(f"\n{BOLD}Breath Pattern Classifier — Live Demo Mode{RESET}")
    print(f"Model : {model_path}")
    print(f"Classes: {', '.join(labels)}")
    print(f"SR: {sr} Hz  |  Target: {target_s:.1f}s  |  Device: {device}")
    print(f"Duration thresholds: inhale={thresholds['inhale']:.2f}s, exhale={thresholds['exhale']:.2f}s")
    print(f"Confidence: {confidence_threshold:.0%}  |  Margin: {margin_threshold:.0%}  |  Temp: {temperature}")
    print(f"Listening... (Ctrl+C to stop)\n{'─' * 60}")

    try:
        with sd.InputStream(samplerate=sr, channels=1, dtype="float32", blocksize=CHUNK) as stream:
            noise_floor = calibrate_noise(stream, sr, CHUNK, calibration_s, silence_threshold)
            print(f"{DIM}Noise floor set to {noise_floor:.5f}{RESET}")

            while True:
                chunk, _ = stream.read(CHUNK)
                chunk = chunk[:, 0].astype(np.float32)
                chunk = chunk - float(np.mean(chunk))

                level = rms(chunk)
                start_gate = max(silence_threshold, noise_floor * start_mult)
                stop_gate = max(silence_threshold * 0.75, noise_floor * stop_mult)

                # Slowly adapt only while quiet.
                if not in_breath and level < start_gate:
                    noise_floor = 0.995 * noise_floor + 0.005 * level

                if not in_breath:
                    pre_roll.append(chunk.copy())

                    if level > start_gate:
                        active_count += 1
                    else:
                        active_count = 0

                    if active_count >= 2:
                        in_breath = True
                        breath_chunks = list(pre_roll)
                        silent_count = 0
                        printed_waiting = False
                        print(f"\r{DIM}  [breath detected]{RESET}          ", end="", flush=True)
                    else:
                        if not printed_waiting:
                            print(f"\r{DIM}  [silence]{RESET}          ", end="", flush=True)
                            printed_waiting = True
                    continue

                breath_chunks.append(chunk.copy())
                breath_s = len(breath_chunks) * chunk_s

                if level < stop_gate:
                    silent_count += 1
                else:
                    silent_count = 0

                ended = silent_count * chunk_s >= end_silence_s
                too_long = breath_s >= max_breath_s
                if not ended and not too_long:
                    continue

                raw = np.concatenate(breath_chunks)
                if silent_count > 0:
                    raw = raw[:max(1, len(raw) - silent_count * CHUNK)]

                in_breath = False
                active_count = 0
                silent_count = 0
                breath_chunks = []
                pre_roll.clear()
                printed_waiting = False

                if breath_s < min_breath_s:
                    print(f"\r{DIM}  [too short]{RESET}          ", end="", flush=True)
                    continue

                clip, info = prepare_clip(raw, sr=sr, target_s=target_s,
                                          silence_threshold=max(silence_threshold, noise_floor * 1.5),
                                          return_info=True)
                duration = float(info["active_duration"])
                peaks = int(info["peak_count"])
                if peaks == 0:
                    peaks = count_energy_peaks(raw, sr)

                if len(clip) != target_len:
                    # Should not happen, just keeping it safe.
                    clip = clip[:target_len]
                    if len(clip) < target_len:
                        clip = np.pad(clip, (0, target_len - len(clip)))

                probs, top3 = classify_clip(model, labels, clip, device, temperature, sr)
                final_label, final_conf, note = apply_demo_rules(
                    probs, labels, duration, peaks, thresholds,
                    double_min_prob=double_min_prob,
                    use_rules=not no_rules
                )

                sorted_probs = sorted(probs, reverse=True)
                margin = float(sorted_probs[0] - sorted_probs[1]) if len(sorted_probs) > 1 else 1.0

                if final_conf >= confidence_threshold and margin >= margin_threshold:
                    print_prediction(final_label, final_conf, top3, colour_map, duration, peaks, note)
                elif show_low:
                    print_prediction(final_label, final_conf, top3, colour_map, duration, peaks,
                                     note + " / low confidence")
                else:
                    print(f"\r{DIM}  [not confident: {final_label} {final_conf:.0%}, margin {margin:.0%}]{RESET}          ",
                          end="", flush=True)

    except KeyboardInterrupt:
        print(f"\n\n{BOLD}Stopped.{RESET}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="breath_model.pt")
    parser.add_argument("--silence", type=float, default=0.0015)
    parser.add_argument("--confidence", type=float, default=0.70)
    parser.add_argument("--margin", type=float, default=0.08)
    parser.add_argument("--temperature", type=float, default=0.70)
    parser.add_argument("--start-mult", type=float, default=4.0)
    parser.add_argument("--stop-mult", type=float, default=2.0)
    parser.add_argument("--end-silence", type=float, default=0.35)
    parser.add_argument("--min-breath", type=float, default=0.18)
    parser.add_argument("--max-breath", type=float, default=4.0)
    parser.add_argument("--calibration", type=float, default=2.0)
    parser.add_argument("--show-low", action="store_true")
    parser.add_argument("--no-rules", action="store_true", help="Use pure CNN output only")
    parser.add_argument("--inhale-threshold", type=float, default=None,
                        help="Override saved short/long inhale threshold")
    parser.add_argument("--exhale-threshold", type=float, default=None,
                        help="Override saved short/long exhale threshold")
    parser.add_argument("--double-min-prob", type=float, default=0.18,
                        help="Minimum model support before two-peak rule says two_short_exhales")
    args = parser.parse_args()

    run(args.model, args.silence, args.confidence, args.margin, args.temperature,
        args.start_mult, args.stop_mult, args.end_silence, args.min_breath,
        args.max_breath, args.calibration, args.show_low, args.no_rules,
        args.inhale_threshold, args.exhale_threshold, args.double_min_prob)
