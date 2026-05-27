"""
Evaluate a saved breath_model.pt and generate a confusion matrix.

Usage:
    python eval.py
    python eval.py --model breath_model.pt --data_dirs data data_male
"""

import argparse
import torch
import numpy as np
from torch.utils.data import DataLoader
from sklearn.metrics import classification_report, confusion_matrix

from breath_classifier import (
    BreathCNN, BreathDataset, find_samples, stratified_split,
    plot_confusion_matrix, LABEL_MAP
)

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"


def evaluate(model_path: str, data_dirs: list[str]):
    checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
    labels   = checkpoint["labels"]
    n_classes = len(labels)
    print(f"Loaded model: {model_path}")
    print(f"Classes ({n_classes}): {labels}\n")

    # Patch LABELS into breath_classifier so BreathDataset.index() works
    import breath_classifier
    breath_classifier.LABELS = labels

    all_samples = find_samples(data_dirs)
    if not all_samples:
        raise RuntimeError(f"No samples found in {data_dirs}. Check paths.")

    # Use the same val split as training (same logic, different random seed so results may vary slightly)
    _, val_samples = stratified_split(all_samples, val_frac=0.2)
    print(f"Evaluating on {len(val_samples)} validation samples...\n")

    val_ds = BreathDataset(val_samples, augment_data=False)
    val_dl = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=0)

    model = BreathCNN(n_classes=n_classes).to(DEVICE)
    model.load_state_dict(checkpoint["model_state"])
    model.eval()

    all_preds, all_true = [], []
    with torch.no_grad():
        for x, y in val_dl:
            all_preds.extend(model(x.to(DEVICE)).argmax(1).cpu().tolist())
            all_true.extend(y.tolist())

    report = classification_report(all_true, all_preds, target_names=labels, zero_division=0)
    print(report)
    with open("classification_report.txt", "w") as f:
        f.write(report)
    print("Saved → classification_report.txt")

    cm = confusion_matrix(all_true, all_preds)
    plot_confusion_matrix(cm, labels, path="confusion_matrix.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",     default="breath_model.pt")
    parser.add_argument("--data_dirs", nargs="+", default=["data", "data_male"])
    args = parser.parse_args()

    evaluate(args.model, args.data_dirs)
