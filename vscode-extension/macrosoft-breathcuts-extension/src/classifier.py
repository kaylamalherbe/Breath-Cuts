"""
Live breath Classifer to interface VSCode extension via JSON
------------------------------
Loads a trained breath_model.pt and listens to the microphone in real time,
reads and classifies breath sounds, and outputs JSON results to stdout for the 
VSCode extension to read.
five final demo classes:
    short_inhale, long_inhale, short_exhale, long_exhale, two_short_exhales


Requirements:
    pip install numpy
    pip install torch
    pip install sounddevice
    (breath_classifier.py must be in the same directory)

Usage:
    python classifier.py
    This is intended to be called by the VSCode extension, which will read the 
    JSON output while this process runs as a subprocess
"""
import argparse
from collections import deque
import sys
import json
import time
import numpy as np
import torch
import sounddevice as sd
import os
from breath_classifier import BreathCNN
from live_predict_event import classify_clip, calibrate_noise, apply_demo_rules
from breath_classifier import BreathCNN, prepare_clip, count_energy_peaks, rms

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def run_json_mode(model_filename, silence_threshold: float, confidence_threshold: float,
        margin_threshold: float, temperature: float, start_mult: float, stop_mult: float,
        end_silence_s: float, min_breath_s: float, max_breath_s: float,
        calibration_s: float, show_low: bool, no_rules: bool,
        inhale_threshold: float | None, exhale_threshold: float | None,
        double_min_prob: float):
    
    """
    Runs the breath classifier in a loop, outputting JSON results to stdout.
    Args:
        model_path (str): Path to the trained PyTorch model checkpoint.
        window_s (float): Time window in seconds for each prediction (e.g., 2.0 for 2 seconds).
        silence_threshold (float): RMS threshold below which audio is considered silence.
    
    Output JSON format:
        {
            "label": "breath_type",
            "confidence": 0.85,
            "top3": [("breath_type1", 0.85), ("breath_type2", 0.10), ("breath_type3", 0.05)]
        }
    """
    model_path = os.path.join(BASE_DIR, model_filename)
    # Load model (Silent loading)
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

    target_len = int(target_s * sr)          # must match TARGET_S used during training
    CHUNK      = int(0.05 * sr)         # 50 ms chunks from mic
    chunk_s    = CHUNK / sr

    
    pre_roll = deque(maxlen=max(1, int(0.25 / chunk_s)))
    breath_chunks = []
    in_breath = False
    active_count = 0
    silent_count = 0
    noise_floor = silence_threshold
   
    noise_floor = calibrate_noise(sys.stdin.buffer, sr, CHUNK, calibration_s, silence_threshold)
    while True:
        raw_bytes = sys.stdin.buffer.read(CHUNK)
        audio_np = np.frombuffer(raw_bytes, dtype=np.float32)
        audio_np = audio_np - float(np.mean(audio_np))
        if not raw_bytes: # or len(raw_bytes) < bytes_to_read:
            break
        
        level = rms(audio_np)
        start_gate = max(silence_threshold, noise_floor * start_mult)
        stop_gate = max(silence_threshold * 0.75, noise_floor * stop_mult)

        # Slowly adapt only while quiet.
        if not in_breath and level < start_gate:
            noise_floor = 0.995 * noise_floor + 0.005 * level

        if not in_breath:
            pre_roll.append(audio_np.copy())

            if level > start_gate:
                active_count += 1
            else:
                active_count = 0

            if active_count >= 2:
                in_breath = True
                breath_chunks = list(pre_roll)
                silent_count = 0

        breath_chunks.append(audio_np.copy())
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

        if breath_s < min_breath_s:
            output = {
                "label": "silence",
                "confidence": 1
            }
            print(json.dumps(output), flush=True)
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
            # print(f"Predicted: {final_label} ({final_conf:.2%} confidence, margin {margin:.2%}) - {note}", flush=True)
            output = {
                "label": final_label,
                "confidence": float(final_conf), 
            }
            print(json.dumps(output), flush=True)
        # else:
        #     output = {
        #         "label": "silence",
        #         "confidence": 1
        #     }
        #     print(json.dumps(output), flush=True)
            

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

    run_json_mode(args.model, args.silence, args.confidence, args.margin, args.temperature,
        args.start_mult, args.stop_mult, args.end_silence, args.min_breath,
        args.max_breath, args.calibration, args.show_low, args.no_rules,
        args.inhale_threshold, args.exhale_threshold, args.double_min_prob)
