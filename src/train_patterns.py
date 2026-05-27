import os
import numpy as np
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns
import sys

sys.path.insert(0, os.path.dirname(__file__))
from data_loader import load_dataset, train_test_split_data

GESTURE_LABELS = [
    "long_inhale",
    "short_inhale",
    "long_exhale",
    "short_exhale",
    "double_short_inhale",
    "double_short_exhale",
    "short_exhale_long_exhale",
    "short_exhale_short_inhale",
    "short_inhale_short_exhale",
    "normal_breathing"
]

def train(data_dir: str = "../data/raw", save_path: str = "../models/saved/stage2_patterns.pkl"):
    print("=== Stage 2 — Gesture Pattern Classifier ===\n")

    # load dataset
    X, y, label_map = load_dataset(data_dir, gesture_labels=GESTURE_LABELS)

    if len(X) == 0:
        print("No data found. Check your data/raw/ folder structure.")
        return

    print(f"\nTotal samples: {len(X)}")
    print(f"Feature vector size: {X.shape[1]}")

    # train/test split
    X_train, X_test, y_train, y_test = train_test_split_data(X, y)
    print(f"\nTrain: {len(X_train)} samples")
    print(f"Test:  {len(X_test)} samples")

    # train random forest
    print("\nTraining Random Forest...")
    clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
    clf.fit(X_train, y_train)

    # cross validation
    cv_scores = cross_val_score(clf, X, y, cv=5, scoring="accuracy")
    print(f"\nCross-validation accuracy: {cv_scores.mean():.2%} (+/- {cv_scores.std():.2%})")

    # test set evaluation
    y_pred = clf.predict(X_test)
    print("\nClassification report:")
    print(classification_report(y_test, y_pred, target_names=[label_map[i] for i in range(len(label_map))]))

    # confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    plt.figure(figsize=(12, 10))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=[label_map[i] for i in range(len(label_map))],
        yticklabels=[label_map[i] for i in range(len(label_map))]
    )
    plt.title("Stage 2 — confusion matrix")
    plt.ylabel("Actual")
    plt.xlabel("Predicted")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig("../notebooks/stage2_confusion_matrix.png", dpi=150)
    plt.show()
    print("\nConfusion matrix saved to notebooks/stage2_confusion_matrix.png")

    # save model
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    joblib.dump(clf, save_path)
    print(f"\nModel saved to {save_path}")

    # feature importance
    feature_names = ["rms", "duration", "spectral_centroid", "attack_speed"]
    importances = clf.feature_importances_
    print("\nFeature importances:")
    for name, importance in zip(feature_names, importances):
        print(f"  {name}: {importance:.4f}")

    return clf, label_map


if __name__ == "__main__":
    train()