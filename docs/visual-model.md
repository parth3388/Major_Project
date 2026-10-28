# Visual emotion model (Phase 3 baseline)

Status: pretrained baseline integrated. **No accuracy has been measured yet**;
evaluation needs FER-2013 supplied by the user (see "Evaluation").

## Provenance

| Item | Value |
|------|-------|
| Model | `emotion-ferplus-8` (ONNX Model Zoo), opset 8, CNTK 2.5.1 |
| Source | https://github.com/onnx/models — `validated/vision/body_analysis/emotion_ferplus/model/emotion-ferplus-8.onnx` |
| SHA-256 | `a2a2ba6a335a3b29c21acb6272f962bd3d47f84952aaffa03b60986e04efa61c` (35,040,571 bytes) — matched the official Git-LFS pointer |
| Licence | MIT per the model page; repository metadata says Apache-2.0; training code (microsoft/FERPlus) MIT |
| Training data | FER+ labels (10 crowd taggers) on FER-2013 images, Training split (arXiv:1608.01041) |
| Input | `float32 [1,1,64,64]`, per-image normalised (below) |
| Output | 8 raw scores: neutral, happiness, surprise, sadness, anger, disgust, fear, contempt |
| Manifest | `backend/models/manifest.json` (hash is re-verified on every model load) |

Verification performed: SHA-256/size vs LFS pointer, `onnx.checker`, and replay
of the official test vector (max abs difference 0.0). **That vector validates
the network graph only. It does not validate our preprocessing.**

## Preprocessing

Ported from Microsoft's training code (`src/img_util.py::preproc_img`):

1. Grayscale uint8, 64x64.
2. Histogram equalisation: pixels mapped through the normalised CDF to [-1, 1].
3. Subtract the best-fit plane (least squares over `[1, x, y]`).
4. Divide by the standard deviation (skipped if std <= 1e-6, as upstream).

Where we differ from the original pipeline (approximation; effect unmeasured):

- Original: affine crop from the annotated FER+ face rectangle (`crop_img`,
  scipy), with random shift/scale/rotation augmentation only in training.
  Ours: crop the face detector's box with no margin, resize with OpenCV
  (INTER_AREA shrinking / INTER_LINEAR enlarging).
- Haar boxes and FER+ annotated rectangles are not the same region.
- Dataset path: FER-2013 images are already 48x48 face crops; they are
  upsampled to 64x64 (INTER_LINEAR) and **no detector is run**.

## Probability semantics

```
p8 = softmax(8 scores)                       sums to 1; includes contempt
contempt_probability = p8[contempt]          diagnostic only
p7[c] = p8[c] / (1 - p8[contempt])           7 supported classes, sums to 1
                                             (None if p8[contempt] ~ 1)
```

Decision (in order):

1. non-finite scores -> `uncertain` (`degenerate_output`)
2. contempt is the top class -> `uncertain` (`contempt_top`); never relabelled
3. top `p8` < `MINDPULSE_VISUAL_MIN_CONFIDENCE` -> `uncertain` (`low_confidence`)
4. otherwise label = top class, `confidence` = its **p8** (not the inflated p7)
5. no face detected -> `uncertain` (`no_face`), no probabilities

`supported_probabilities` (p7) is what multimodal fusion should consume in
Phase 5. The 0.5 threshold is a **placeholder**; it must be tuned on a
validation split, never on the test split. Softmax outputs of a small CNN are
not calibrated probabilities.

Stored per event (existing schema, unchanged): `timestamp`, `modality=visual`,
`label`, `confidence` (NULL when uncertain). Probability vectors, face boxes and
frames are returned in the API response only and are never stored or logged.

## Face detection

`HaarFaceDetector` (OpenCV bundled `haarcascade_frontalface_default.xml`)
behind the `FaceDetector` protocol (`detector.py`), so it can be replaced
without touching inference code. Largest face wins; `face_count` is reported.
Limitations: frontal faces, lighting/occlusion sensitive, false positives and
negatives. Its quality on real webcam frames is **not yet measured**.
MediaPipe was evaluated and rejected for this baseline because version 1.1.0
ships no bundled detector model (a separate asset would need approval).

## Evaluation

```powershell
cd backend
.venv\Scripts\python -m app.ml.visual.evaluate --csv ..\data\fer2013\fer2013.csv --usage PrivateTest --out ..\docs\eval_visual_privatetest.json
```

Reports, for both forced-choice (argmax over 7) and the production uncertainty
gate: per-class precision/recall/F1, macro/weighted F1, confusion matrix with an
"abstained" column, coverage, latency, plus provenance and environment.
Scored against the **original FER-2013 labels** (not FER+); this is not the
condition the model was trained under and will understate FER+-style results.
Latency reported by the script is the model path only (no JPEG decode/network).
The script has only been exercised on synthetic data so far.

## Known limitations

- Acted/noisy in-the-wild data; known label noise in FER-2013.
- 64x64 grayscale input; demographic and lighting bias are unmeasured.
- A facial expression does not establish an inner feeling (Barrett et al., 2019).
- Baseline detector weaker than modern detectors; single largest face only.
- No rate limiting on `/api/emotion/predict` yet; every frame is a DB write.
