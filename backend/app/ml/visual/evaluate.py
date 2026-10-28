"""Offline evaluation on FER-2013-style data. Kept apart from the web path.

Usage (once YOU have obtained FER-2013 under its own terms):
  python -m app.ml.visual.evaluate --csv ../data/fer2013/fer2013.csv \
      --usage PrivateTest --out ../docs/eval_visual_privatetest.json

Input: the Kaggle `fer2013.csv` (columns: emotion, pixels, Usage; 48x48 grayscale).
FER-2013 label ids: 0 angry, 1 disgust, 2 fear, 3 happy, 4 sad, 5 surprise, 6 neutral.

Reported numbers are whatever this script measures; nothing here is a claim.
Caveat: the model was trained on FER+ re-annotations of FER-2013 *Training*
images; scoring against the original FER-2013 labels is a different labelling
and will not reproduce FER+ benchmark conditions.
"""

import argparse
import csv
import json
import platform
import sys
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.enums import EmotionLabel

FER2013_CLASSES: tuple[EmotionLabel, ...] = (
    EmotionLabel.ANGRY,
    EmotionLabel.DISGUST,
    EmotionLabel.FEAR,
    EmotionLabel.HAPPY,
    EmotionLabel.SAD,
    EmotionLabel.SURPRISE,
    EmotionLabel.NEUTRAL,
)
# Network class name -> FER-2013 class index (contempt has none).
_NAME_TO_IDX = {
    "anger": 0, "disgust": 1, "fear": 2, "happiness": 3,
    "sadness": 4, "surprise": 5, "neutral": 6,
}
ABSTAIN = -1


def load_fer2013_csv(path: Path, usage: str) -> Iterator[tuple[np.ndarray, int]]:
    """Yield (48x48 uint8 image, label_index) for rows whose Usage == usage."""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"emotion", "pixels", "Usage"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing columns: {sorted(missing)}")
        for row in reader:
            if row["Usage"] != usage:
                continue
            label = int(row["emotion"])
            if not 0 <= label < len(FER2013_CLASSES):
                raise ValueError(f"unexpected emotion id {label}")
            pixels = np.asarray(row["pixels"].split(), dtype=np.int64)
            if pixels.size != 48 * 48 or pixels.min() < 0 or pixels.max() > 255:
                raise ValueError("expected 2304 pixel values in 0..255")
            yield pixels.astype(np.uint8).reshape(48, 48), label


def confusion_matrix(y_true, y_pred, n_classes: int) -> np.ndarray:
    """Rows = true class; columns = predicted classes + a final 'abstained' column."""
    cm = np.zeros((n_classes, n_classes + 1), dtype=np.int64)
    for t, p in zip(y_true, y_pred):
        cm[t, n_classes if p == ABSTAIN else p] += 1
    return cm


def classification_report(y_true, y_pred, n_classes: int) -> dict:
    """Per-class precision/recall/F1, macro/weighted F1, coverage.

    Abstentions count as misses for recall (they stay in the denominator) and
    are excluded from precision's denominator (nothing was predicted).
    """
    cm = confusion_matrix(y_true, y_pred, n_classes)
    support = cm.sum(axis=1)
    predicted = cm[:, :n_classes].sum(axis=0)
    tp = np.diag(cm[:, :n_classes])
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(predicted > 0, tp / predicted, 0.0)
        recall = np.where(support > 0, tp / support, 0.0)
        f1 = np.where(
            precision + recall > 0, 2 * precision * recall / (precision + recall), 0.0
        )
    n = int(support.sum())
    covered = int(cm[:, :n_classes].sum())
    return {
        "n": n,
        "coverage": covered / n if n else 0.0,
        "accuracy_over_all": float(tp.sum() / n) if n else 0.0,
        "accuracy_over_covered": float(tp.sum() / covered) if covered else 0.0,
        "macro_f1": float(f1.mean()),
        "weighted_f1": float((f1 * support).sum() / n) if n else 0.0,
        "per_class": {
            FER2013_CLASSES[i].value: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i in range(n_classes)
        },
        "confusion_matrix": {
            "rows_true": [c.value for c in FER2013_CLASSES],
            "cols_pred": [c.value for c in FER2013_CLASSES] + ["abstained"],
            "values": cm.tolist(),
        },
    }


def _argmax7(estimate) -> int:
    """Forced choice over the 7 supported classes (ignores the uncertainty gate)."""
    p7 = estimate.supported_probabilities
    if not p7:
        return ABSTAIN
    return _NAME_TO_IDX[max(p7, key=p7.get)]


def _gated(estimate) -> int:
    """Production decision: uncertain results abstain."""
    if estimate.uncertain or estimate.top_class is None:
        return ABSTAIN
    return _NAME_TO_IDX[estimate.top_class]


def latency_summary(latencies_ms: list[float]) -> dict:
    if not latencies_ms:
        return {}
    a = np.asarray(latencies_ms)
    return {
        "n": int(a.size),
        "mean_ms": float(a.mean()),
        "median_ms": float(np.median(a)),
        "p95_ms": float(np.percentile(a, 95)),
        "max_ms": float(a.max()),
    }


def evaluate(samples, estimator, *, limit: int | None = None) -> dict:
    """Run `estimator.estimate_cropped_face` over (image, label) samples."""
    y_true, y_forced, y_gated, latencies = [], [], [], []
    reasons: dict[str, int] = {}
    started = time.perf_counter()
    for i, (image, label) in enumerate(samples):
        if limit is not None and i >= limit:
            break
        t0 = time.perf_counter()
        est = estimator.estimate_cropped_face(image)
        latencies.append((time.perf_counter() - t0) * 1000)  # wall time incl. overhead
        y_true.append(label)
        y_forced.append(_argmax7(est))
        y_gated.append(_gated(est))
        if est.reason:
            reasons[est.reason] = reasons.get(est.reason, 0) + 1
    k = len(FER2013_CLASSES)
    return {
        "n_samples": len(y_true),
        "forced_choice_argmax7": classification_report(y_true, y_forced, k),
        "with_uncertainty_gate": classification_report(y_true, y_gated, k),
        "uncertain_reasons": reasons,
        "latency_model_path_ms": latency_summary(latencies),
        "wall_seconds": time.perf_counter() - started,
    }


def environment_info() -> dict:
    import cv2
    import onnxruntime

    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "numpy": np.__version__,
        "onnxruntime": onnxruntime.__version__,
        "opencv": cv2.__version__,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.ml.visual.evaluate")
    parser.add_argument("--csv", required=True, type=Path)
    parser.add_argument("--usage", default="PrivateTest",
                        choices=["Training", "PublicTest", "PrivateTest"])
    parser.add_argument("--min-confidence", type=float, default=0.5)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    from app.config import Settings
    from app.ml.visual.model import ModelManifest, VisualModelUnavailable
    from app.ml.visual.provider import build_estimator

    if args.usage == "Training":
        print("WARNING: 'Training' rows were used to train the model; "
              "metrics are NOT held-out.", file=sys.stderr)
    try:
        estimator = build_estimator(Settings(visual_min_confidence=args.min_confidence))
    except VisualModelUnavailable as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    manifest = ModelManifest.load()
    result = evaluate(load_fer2013_csv(args.csv, args.usage), estimator, limit=args.limit)
    result["provenance"] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "model": manifest.name,
        "model_version": manifest.version,
        "weights_sha256": manifest.sha256,
        "dataset_file": args.csv.name,
        "split": args.usage,
        "min_confidence": args.min_confidence,
        "face_detection": "bypassed (already-cropped 48x48 images, upsampled to 64x64)",
        "label_note": "scored against original FER-2013 labels, not FER+ re-annotations",
        "environment": environment_info(),
    }
    text = json.dumps(result, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
