import os
import numpy as np
import librosa
from features import extract_feature_vector

GESTURE_LABELS = [
    "short_exhale",
    "long_exhale", 
    "sharp_exhale",
    "slow_inhale",
    "rhythmic",
    "silence"
]

def load_dataset(data_dir: str, sr: int = 16000) -> tuple:
    """
    Loads labelled wav files from data_dir and extracts features.
    
    Expected folder structure:
        data/raw/
            short_exhale/
                001.wav
                002.wav
            long_exhale/
                001.wav
            ...
    
    Args:
        data_dir: path to the raw data folder
        sr: sample rate (default 16000)
    
    Returns:
        X: numpy array of shape (n_samples, 4) — feature vectors
        y: numpy array of shape (n_samples,) — integer labels
        label_map: dict mapping integer -> gesture name
    """
    X = []
    y = []
    label_map = {i: label for i, label in enumerate(GESTURE_LABELS)}
    label_to_int = {label: i for i, label in enumerate(GESTURE_LABELS)}

    for label in GESTURE_LABELS:
        label_dir = os.path.join(data_dir, label)

        if not os.path.exists(label_dir):
            print(f"Warning: folder not found for label '{label}' — skipping")
            continue

        files = [f for f in os.listdir(label_dir) if f.endswith(".wav")]

        if len(files) == 0:
            print(f"Warning: no .wav files found in '{label_dir}' — skipping")
            continue

        print(f"Loading {len(files)} samples for '{label}'...")

        for filename in files:
            filepath = os.path.join(label_dir, filename)
            try:
                audio, _ = librosa.load(filepath, sr=sr, mono=True)
                features = extract_feature_vector(audio, sr=sr)
                X.append(features)
                y.append(label_to_int[label])
            except Exception as e:
                print(f"  Skipping {filename}: {e}")

    X = np.array(X)
    y = np.array(y)

    print(f"\nDataset loaded: {X.shape[0]} samples, {X.shape[1]} features")
    print(f"Label distribution:")
    for i, label in label_map.items():
        count = np.sum(y == i)
        if count > 0:
            print(f"  {label}: {count} samples")

    return X, y, label_map


def train_test_split_data(X: np.ndarray, y: np.ndarray, test_size: float = 0.2, random_state: int = 42) -> tuple:
    """
    Splits dataset into train and test sets.
    
    Args:
        X: feature matrix
        y: labels
        test_size: proportion for test set (default 0.2 = 20%)
        random_state: for reproducibility
    
    Returns:
        X_train, X_test, y_train, y_test
    """
    from sklearn.model_selection import train_test_split
    return train_test_split(X, y, test_size=test_size, random_state=random_state, stratify=y)