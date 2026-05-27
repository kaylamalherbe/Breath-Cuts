import numpy as np
import librosa

def extract_features(audio: np.ndarray, sr: int = 16000) -> dict:
    """
    Extract breath gesture features from an audio segment.
    
    Args:
        audio: numpy array of audio samples
        sr: sample rate (default 16000)
    
    Returns:
        dict of feature name -> value
    """

    # RMS — overall breath intensity
    rms = float(np.sqrt(np.mean(audio ** 2)))

    # Duration — length of the audio segment in seconds
    duration = float(len(audio) / sr)

    # Spectral centroid — frequency character (bright vs dark)
    centroid = librosa.feature.spectral_centroid(y=audio, sr=sr)
    spectral_centroid = float(np.mean(centroid))

    # Attack speed — how fast the breath ramps up
    # measured as RMS of first 20% vs last 20% of the segment
    split = int(len(audio) * 0.2)
    attack = float(np.sqrt(np.mean(audio[:split] ** 2)))
    decay = float(np.sqrt(np.mean(audio[-split:] ** 2)))
    attack_speed = attack / (decay + 1e-6)

    return {
        "rms": rms,
        "duration": duration,
        "spectral_centroid": spectral_centroid,
        "attack_speed": attack_speed
    }


def extract_feature_vector(audio: np.ndarray, sr: int = 16000) -> np.ndarray:
    """
    Returns features as a flat numpy array for model input.
    Order: [rms, duration, spectral_centroid, attack_speed]
    """
    features = extract_features(audio, sr)
    return np.array([
        features["rms"],
        features["duration"],
        features["spectral_centroid"],
        features["attack_speed"]
    ])


def load_audio(filepath: str, sr: int = 16000) -> tuple:
    """
    Load a .wav file and return audio array and sample rate.
    """
    audio, sr = librosa.load(filepath, sr=sr, mono=True)
    return audio, sr