"""Visual emotion estimation: detection -> preprocessing -> ONNX -> estimate.

Two entry points share the same preprocessing/decision logic:
  * `estimate_frame`        production webcam path (bytes -> detector -> crop)
  * `estimate_cropped_face` dataset path for already-cropped faces (no detector)
Probability vectors are returned to the caller and never persisted here.
"""

import time
from dataclasses import dataclass
from datetime import datetime

import numpy as np

from app.enums import EmotionLabel
from app.ml.visual import preprocess
from app.ml.visual.detector import FaceDetector
from app.ml.visual.labels import (
    CLASS_TO_LABEL,
    CONTEMPT_CLASS,
    MODEL_CLASSES,
    SUPPORTED_CLASSES,
)
from app.ml.visual.model import EmotionOnnxModel
from app.timeutil import utcnow

REASON_NO_FACE = "no_face"
REASON_LOW_CONFIDENCE = "low_confidence"
REASON_CONTEMPT_TOP = "contempt_top"
REASON_DEGENERATE = "degenerate_output"


@dataclass(frozen=True)
class VisualEstimate:
    timestamp: datetime
    label: EmotionLabel  # EmotionLabel.UNCERTAIN when no decision is made
    confidence: float | None  # softmax prob of the top class; None when uncertain
    reason: str | None  # why uncertain
    top_class: str | None  # raw network top class (diagnostic)
    top_probability: float | None  # raw top softmax prob (diagnostic)
    probabilities: dict[str, float] | None  # 8-class softmax incl. contempt
    supported_probabilities: dict[str, float] | None  # 7 classes, renormalised
    contempt_probability: float | None
    face_box: tuple[int, int, int, int] | None
    face_count: int
    latency_ms: float
    model: str | None

    @property
    def uncertain(self) -> bool:
        return self.label == EmotionLabel.UNCERTAIN


def softmax(scores: np.ndarray) -> np.ndarray:
    shifted = scores - np.max(scores)
    exp = np.exp(shifted)
    return exp / exp.sum()


def interpret_scores(
    scores: np.ndarray, min_confidence: float
) -> tuple[EmotionLabel, float | None, str | None, dict, dict | None, float]:
    """Turn 8 raw scores into (label, confidence, reason, p8, p7, contempt_p).

    Rules, in order:
      1. non-finite scores              -> uncertain (degenerate_output)
      2. contempt is the top class      -> uncertain (contempt_top)
      3. top p8 < min_confidence        -> uncertain (low_confidence)
      4. otherwise the top supported class with confidence = its p8
    """
    if scores.shape != (len(MODEL_CLASSES),) or not np.all(np.isfinite(scores)):
        return EmotionLabel.UNCERTAIN, None, REASON_DEGENERATE, {}, None, float("nan")

    p8 = softmax(scores)
    p8_by_class = {c: float(p) for c, p in zip(MODEL_CLASSES, p8)}
    contempt_p = p8_by_class[CONTEMPT_CLASS]

    supported_mass = 1.0 - contempt_p
    p7: dict[str, float] | None = None
    if supported_mass > 1e-9:
        p7 = {c: p8_by_class[c] / supported_mass for c in SUPPORTED_CLASSES}

    top_class = MODEL_CLASSES[int(np.argmax(p8))]
    top_p = p8_by_class[top_class]
    if top_class == CONTEMPT_CLASS:
        return EmotionLabel.UNCERTAIN, None, REASON_CONTEMPT_TOP, p8_by_class, p7, contempt_p
    if top_p < min_confidence:
        return EmotionLabel.UNCERTAIN, None, REASON_LOW_CONFIDENCE, p8_by_class, p7, contempt_p
    return CLASS_TO_LABEL[top_class], top_p, None, p8_by_class, p7, contempt_p


class VisualEmotionEstimator:
    def __init__(
        self,
        model: EmotionOnnxModel,
        detector: FaceDetector,
        *,
        min_confidence: float = 0.5,
        max_bytes: int = 2_000_000,
        max_pixels: int = 16_000_000,
    ):
        self._model = model
        self._detector = detector
        self.min_confidence = min_confidence
        self.max_bytes = max_bytes
        self.max_pixels = max_pixels

    @property
    def model_name(self) -> str:
        return self._model.name

    def _estimate_from_crop64(
        self, img64: np.ndarray, box, face_count: int, started: float
    ) -> VisualEstimate:
        scores = self._model.scores(preprocess.to_network_input(img64))
        label, conf, reason, p8, p7, contempt_p = interpret_scores(scores, self.min_confidence)
        top_class = max(p8, key=p8.get) if p8 else None
        return VisualEstimate(
            timestamp=utcnow(),
            label=label,
            confidence=conf,
            reason=reason,
            top_class=top_class,
            top_probability=p8[top_class] if top_class else None,
            probabilities=p8 or None,
            supported_probabilities=p7,
            contempt_probability=None if not p8 else contempt_p,
            face_box=box,
            face_count=face_count,
            latency_ms=(time.perf_counter() - started) * 1000,
            model=self.model_name,
        )

    def estimate_gray(self, gray: np.ndarray) -> VisualEstimate:
        """Run detection + inference on a decoded grayscale frame."""
        started = time.perf_counter()
        faces = self._detector.detect(gray)
        if not faces:
            return VisualEstimate(
                timestamp=utcnow(),
                label=EmotionLabel.UNCERTAIN,
                confidence=None,
                reason=REASON_NO_FACE,
                top_class=None,
                top_probability=None,
                probabilities=None,
                supported_probabilities=None,
                contempt_probability=None,
                face_box=None,
                face_count=0,
                latency_ms=(time.perf_counter() - started) * 1000,
                model=self.model_name,
            )
        face = faces[0]  # largest face
        crop = preprocess.crop_box(gray, face.as_tuple())
        img64 = preprocess.resize_to_input(crop)
        return self._estimate_from_crop64(img64, face.as_tuple(), len(faces), started)

    def estimate_frame(self, data: bytes) -> VisualEstimate:
        """Decode JPEG/PNG bytes (in memory) and estimate. Raises InvalidImageError."""
        gray = preprocess.decode_image(
            data, max_bytes=self.max_bytes, max_pixels=self.max_pixels
        )
        return self.estimate_gray(gray)

    def estimate_cropped_face(self, gray: np.ndarray) -> VisualEstimate:
        """Dataset path: `gray` is an already-cropped face (e.g. FER-2013 48x48).

        No face detection; the image is resized to 64x64 and normalised the same
        way as production frames.
        """
        started = time.perf_counter()
        if gray.ndim != 2 or gray.dtype != np.uint8 or gray.size == 0:
            raise preprocess.InvalidImageError(
                "invalid_image", "expected a non-empty 2-D uint8 grayscale image"
            )
        return self._estimate_from_crop64(
            preprocess.resize_to_input(gray), None, 1, started
        )
