#!/usr/bin/env python3
"""Evaluate a saved breath model checkpoint on a validation split.

Usage:
    python model/evaluate_model.py --model model/breath_model.pt --data_dirs data data_male
"""

import argparse
import os
import random
import sys

import torch
from sklearn.metrics import classification_report, confusion_matrix
from torch.utils.data import DataLoader

sys.path.insert(0, os.path.dirname(__file__))
import breath_classifier as bc


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate saved breath model on a validation split")
    parser.add_argument("--model", default="breath_model.pt",
                        help="Path to the saved checkpoint")
    parser.add_argument("--data_dirs", nargs="+", default=["data", "data_male"],
                        help="One or more dataset root directories")
    parser.add_argument("--val-frac", type=float, default=0.2,
                        help="Validation split fraction")
    parser.add_argument("--batch", type=int, default=32,
                        help="Validation batch size")
    parser.add_argument("--seed", type=int, default=42,
                        help="Random seed for deterministic split")
    parser.add_argument("--device", choices=["auto", "cpu", "mps"], default="auto",
                        help="Device to use for evaluation")
    return parser.parse_args()


def main():
    args = parse_args()
    checkpoint_path = args.model
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    labels = checkpoint["labels"]
    sr = checkpoint.get("sr", bc.SR)
    if sr != bc.SR:
        print(f"Warning: checkpoint sample rate {sr} differs from breath_classifier SR {bc.SR}")

    device = "cpu"
    if args.device == "mps":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    elif args.device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"

    random.seed(args.seed)
    samples = bc.find_samples(args.data_dirs)
    if not samples:
        raise RuntimeError(f"No samples found in {args.data_dirs}")

    # Use a deterministic stratified split so evaluation is repeatable.
    train_samples, val_samples = bc.stratified_split(samples, args.val_frac)
    print(f"Found {len(samples)} samples; using {len(val_samples)} for validation")

    bc.LABELS = labels
    val_ds = bc.BreathDataset(val_samples, augment_data=False)
    val_dl = DataLoader(val_ds, batch_size=args.batch, shuffle=False, num_workers=0)

    model = bc.BreathCNN(n_classes=len(labels)).to(device)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()

    all_true = []
    all_preds = []
    with torch.no_grad():
        for x, y in val_dl:
            x = x.to(device)
            logits = model(x)
            preds = logits.argmax(dim=1).cpu().tolist()
            all_preds.extend(preds)
            all_true.extend(y.tolist())

    if not all_true:
        raise RuntimeError("Validation set is empty")

    accuracy = sum(1 for p, t in zip(all_preds, all_true) if p == t) / len(all_true)
    print(f"\nValidation accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)\n")
    print(classification_report(all_true, all_preds, target_names=labels, zero_division=0))
    cm = confusion_matrix(all_true, all_preds)
    print("Confusion matrix:")
    print(cm)


if __name__ == "__main__":
    main()
