# Breath Control for VSCode

An accessibility tool that enables hands-free control of VSCode through breath gestures. The system captures microphone input, classifies breath patterns using a trained CNN, and fires the corresponding VSCode commands in real time.

---

## Table of Contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Setup](#setup)
  - [Python Environment](#python-environment)
  - [VSCode Extension](#vscode-extension)
- [Running the Extension](#running-the-extension)
- [Project Structure](#project-structure)
- [ML Pipeline](#ml-pipeline)
  - [Model Architecture](#model-architecture)
  - [Feature Extraction](#feature-extraction)
  - [Training](#training)
  - [Evaluation](#evaluation)
  - [Live Prediction](#live-prediction)
- [Gesture Mappings](#gesture-mappings)
- [Performance](#performance)
- [Platform Notes](#platform-notes)

---

## Final Poster
![alt text](image.png)

## Overview

Breath Control converts breath gestures detected via microphone into VSCode keyboard shortcuts, enabling hands-free code editing. The classification pipeline runs entirely on-device: a Python subprocess performs real-time inference using a trained `BreathCNN` model, and the extension's TypeScript host listens for JSON results over stdout to fire the mapped VSCode commands.

![ML Pipeline](docs/images/ml_pipeline_diagram.svg)

---

## Prerequisites

| Dependency | Install |
|---|---|
| Python 3.11+ | [python.org](https://www.python.org/) |
| PortAudio (Mac) | `brew install portaudio` |
| ffmpeg | `brew install ffmpeg` |
| Node.js 18+ | [nodejs.org](https://nodejs.org/) |
| TypeScript | `npm install -g typescript` |

> **Note:** ffmpeg is required to convert `.mp3` and `.aac` training recordings to WAV. PortAudio is required by `sounddevice` for microphone capture.

---

## Setup

### Python Environment

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt
```

### VSCode Extension

The active extension lives in `vscode-extension/macrosoft-breathcuts-extension/`.

```bash
cd vscode-extension/macrosoft-breathcuts-extension

# Install Node dependencies
npm install

# Compile TypeScript
npm run compile
```

---

## Running the Extension

1. Open the `vscode-extension/macrosoft-breathcuts-extension/` folder directly in VSCode (the extension **must** be opened from this folder, not the repo root).
2. Press **F5** with `src/extension.ts` open — this launches a new Extension Development Host window.
3. In the development window, open the Command Palette (`Ctrl/Cmd + Shift + P`) and run:
   **`Start Audio Visualizer (Microphone)`**
4. An onboarding panel opens to guide you through the five supported gestures.
5. Once active, the status bar shows the detected gesture and confidence in real time.
6. To stop, run **`Stop Audio Visualizer`** from the Command Palette.

> The extension spawns `src/classifier.py` as a subprocess. Make sure the `venv` Python is accessible as `python3` on your `PATH`, or update the script path in `extension.ts`.

### Configuring Gesture Mappings

Gesture-to-command bindings are configurable via VSCode settings:

`Settings → Extensions → BreathCuts Audio Visualizer Settings`

Each gesture maps to any valid VSCode command ID (e.g. `workbench.action.files.save`).

---

## Project Structure

```
breath-control/
├── data/                          # Training recordings (gitignored)
│   └── <Person>/
│       └── <Mic>/
│           └── <label>/
│               └── sample_N.mp3
│
├── model/                         # Classifier and inference scripts
│   ├── breath_classifier.py       # BreathCNN definition, training loop, augmentation
│   ├── eval.py                    # Evaluate a checkpoint + regenerate confusion matrix
│   ├── evaluate_model.py          # Deterministic evaluation with configurable seed
│   ├── live_predict.py            # Real-time CLI prediction (sliding window)
│   ├── live_predict_event.py      # Real-time CLI prediction (event-based, breath onset detection)
│   ├── breath_model.pt            # Trained model checkpoint (gitignored)
│   ├── training_history.json      # Loss and accuracy curves from last training run
│   ├── training_curves.png        # Training visualisation
│   ├── confusion_matrix.png       # Confusion matrix from last eval
│   └── classification_report.txt  # Per-class precision/recall/F1
│
├── src/                           # Supporting Python modules
│   ├── features.py                # Lightweight 4-feature extractor (RMS, duration, centroid, attack)
│   ├── data_loader.py             # Dataset loader for the sklearn pipeline
│   ├── train_gate.py              # Stage 1 gate: breath vs silence (Random Forest)
│   ├── train_intensity.py         # Stage 3 estimator: breath intensity (Ridge Regression)
│   └── train_patterns.py          # Stage 2 gesture classifier (Random Forest, 4-feature)
│
├── vscode-extension/
│   └── macrosoft-breathcuts-extension/   # Active VSCode extension
│       ├── src/
│       │   ├── extension.ts              # Extension entry point, subprocess management
│       │   ├── audioVisualizer.ts        # Inline text visualiser
│       │   ├── classifier.py             # Python classifier called by the extension
│       │   ├── breath_model.pt           # Model weights bundled with the extension
│       │   ├── webview/
│       │   │   └── webview.ts            # Onboarding webview HTML/CSS
│       │   ├── audioSources/             # Microphone and system audio wrappers
│       │   └── fftProviders/             # FFT computation
│       ├── assets/
│       │   └── inline-visualiser.txt     # Default visualisation file
│       ├── package.json
│       └── tsconfig.json
│
├── docs/
│   └── images/                    # Diagrams and plots
│
├── requirements.txt               # Python dependencies
└── README.md
```

---

## ML Pipeline

### Model Architecture

The classifier is a depthwise-separable **BreathCNN** implemented in PyTorch. It takes a multi-channel spectrogram representation and classifies it into one of five breath gesture classes.

```
Input (1 × F × T)
  │
  ├─ Conv2d(1→32) + BN + ReLU
  ├─ DWBlock(32→64,  stride=2)
  ├─ DWBlock(64→128, stride=2)
  ├─ DWBlock(128→256, stride=2)
  ├─ DWBlock(256→256, stride=2)
  ├─ DWBlock(256→256, stride=2)
  └─ AdaptiveAvgPool2d(1)
       │
       └─ Flatten → Dropout(0.5) → Linear(256→128) → ReLU → Dropout(0.3) → Linear(128→n_classes)
```

Each `DWBlock` is a depthwise convolution followed by a pointwise `1×1` conv, batch norm, and ReLU — a lightweight MobileNet-style block.

**Training details:**

| Hyperparameter | Value |
|---|---|
| Input sample rate | 16 000 Hz |
| Clip length | 3.0 s |
| Epochs | 60 (30 for fine-tuning) |
| Batch size | 32 |
| Learning rate | 8×10⁻⁴ (cosine decay, 5-epoch warmup) |
| Optimiser | AdamW (weight decay 1×10⁻³) |
| Loss | KL divergence (soft labels via Mixup) |
| Device | Apple MPS / CPU |

### Feature Extraction

Each audio clip is converted to a stacked feature map with **97 channels** at hop length 256:

| Feature | Channels | Description |
|---|---|---|
| Log-mel spectrogram | 40 | Energy across 40 mel frequency bands |
| Chroma STFT | 12 | Pitch class energy |
| MFCC | 13 | Cepstral coefficients |
| Delta MFCC | 13 | First-order MFCC derivatives |
| Delta log-mel | 40 | First-order mel derivatives |
| Spectral contrast | 7 | Peak-to-valley contrast per sub-band |
| Tonnetz | 6 | Tonal centroid features |
| Zero-crossing rate | 1 | Signal sign changes |
| RMS energy | 1 | Overall loudness per frame |

All channels are per-feature normalised (mean/std) before being fed to the network.

### Training

```bash
cd model

# Train from scratch
python breath_classifier.py --train --data_dirs ../data

# Warm-start from an existing checkpoint (fewer epochs, lower LR)
python breath_classifier.py --train --data_dirs ../data --finetune breath_model.pt
```

**Expected dataset layout:**

```
data/
└── <PersonName>/
    └── <MicName>/
        ├── long_inhale/
        │   ├── sample_1.mp3
        │   └── ...
        ├── short_exhale/
        ├── short_inhale/
        ├── two_short_exhale/
        └── short_exhale_long_exhale/
```

Supported audio formats: `.mp3`, `.aac`, `.wav`. Non-WAV files are auto-converted via ffmpeg and cached in `model/.audio_cache/`.

**Augmentation strategy:**

- Time stretch, pitch shift, additive noise, volume jitter, time shift, random silence dropout
- Small strata (< 10 samples) receive heavier augmentation
- SpecAugment (frequency and time masking) applied in feature space
- Mixup augmentation blends pairs of training samples with soft labels
- `WeightedRandomSampler` equalises class frequency per epoch regardless of raw counts

### Evaluation

```bash
cd model

# Regenerate confusion matrix and classification report
python eval.py --model breath_model.pt --data_dirs ../data

# Deterministic evaluation with a fixed random seed
python evaluate_model.py --model breath_model.pt --data_dirs ../data --seed 42
```

Outputs: `classification_report.txt`, `confusion_matrix.png`.

### Live Prediction

Two live prediction scripts are provided for testing the model from the terminal independently of the extension:

```bash
cd model

# Event-based: classifies after each breath onset is detected (recommended)
python live_predict_event.py --model breath_model.pt

# Sliding window: classifies on a fixed rolling buffer
python live_predict.py --model breath_model.pt --window 2.0
```

Key flags for `live_predict_event.py`:

| Flag | Default | Description |
|---|---|---|
| `--confidence` | `0.80` | Minimum probability to report a class |
| `--margin` | `0.15` | Minimum gap between top-1 and top-2 probability |
| `--temperature` | `0.45` | Softmax temperature (lower = sharper) |
| `--silence` | `0.002` | RMS threshold for silence detection |
| `--min-breath` | `0.18 s` | Ignore sounds shorter than this |
| `--show-low` | off | Print uncertain predictions too |

---

## Gesture Mappings

| Gesture | Default VSCode Command | Description |
|---|---|---|
| `short_exhale` | `workbench.action.files.save` | Save file |
| `long_inhale` | `editor.action.clipboardCopyAction` | Copy |
| `short_inhale` | `editor.action.commentLine` | Toggle comment |
| `two_short_exhale` | `editor.action.clipboardPasteAction` | Paste |
| `short_exhale_long_exhale` | `editor.action.indentLines` | Indent lines |

All mappings are user-configurable via VSCode settings without requiring a restart.

---

## Performance

Results on the held-out validation set (88.7% overall accuracy, 177 samples):

| Gesture | Precision | Recall | F1 |
|---|---|---|---|
| `long_inhale` | 0.88 | 0.95 | 0.91 |
| `short_exhale` | 0.89 | 0.82 | 0.85 |
| `short_exhale_long_exhale` | 0.96 | 0.90 | 0.93 |
| `short_inhale` | 0.77 | 0.87 | 0.81 |
| `two_short_exhale` | 1.00 | 0.91 | 0.96 |
| **Overall** | **0.90** | **0.89** | **0.89** |

Training used a stratified split (80/20) ensuring every person × mic × label combination appeared in both sets.

---

## Platform Notes

- **Model training:** macOS only — the training pipeline targets Apple MPS (`torch.backends.mps`). It falls back to CPU automatically if MPS is unavailable.
- **Live inference:** macOS only — microphone capture via `sounddevice` requires PortAudio installed via Homebrew.
- **Extension runtime:** the TypeScript extension itself is cross-platform, but the bundled Python classifier (`src/classifier.py`) requires the same macOS Python environment described above.
- Windows support for the ML pipeline is not required — mic capture for other platforms is handled by the integration team.
