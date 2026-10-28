"""Lazy, process-wide access to the visual estimator.

The model is loaded on first use (not at import/startup) so the rest of the API
keeps working when weights are absent; callers get VisualModelUnavailable.
"""

import threading

from app.config import Settings, get_settings
from app.ml.visual.detector import FaceDetector, HaarFaceDetector
from app.ml.visual.estimator import VisualEmotionEstimator
from app.ml.visual.model import EmotionOnnxModel


def build_estimator(settings: Settings, detector: FaceDetector | None = None) -> VisualEmotionEstimator:
    return VisualEmotionEstimator(
        EmotionOnnxModel(),
        detector or HaarFaceDetector(min_size=settings.visual_face_min_size),
        min_confidence=settings.visual_min_confidence,
        max_bytes=settings.visual_max_frame_bytes,
        max_pixels=settings.visual_max_frame_pixels,
    )


class EstimatorHandle:
    """Holds the estimator; `get()` loads it once (thread-safe)."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings
        self._estimator: VisualEmotionEstimator | None = None
        self._lock = threading.Lock()

    def get(self) -> VisualEmotionEstimator:
        if self._estimator is None:
            with self._lock:
                if self._estimator is None:
                    self._estimator = build_estimator(self._settings or get_settings())
        return self._estimator


_default_handle = EstimatorHandle()


def get_estimator_handle() -> EstimatorHandle:
    """FastAPI dependency (override in tests)."""
    return _default_handle
