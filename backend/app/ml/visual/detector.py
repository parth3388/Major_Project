"""Face detector interface and the OpenCV Haar baseline implementation."""

import threading
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np


@dataclass(frozen=True)
class FaceBox:
    x: int
    y: int
    w: int
    h: int

    @property
    def area(self) -> int:
        return self.w * self.h

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.w, self.h)


class FaceDetector(Protocol):
    """Anything that can find faces in a grayscale uint8 image."""

    name: str

    def detect(self, gray: np.ndarray) -> list[FaceBox]: ...


class HaarFaceDetector:
    """OpenCV frontal-face Haar cascade bundled with the opencv wheel.

    Limitations: frontal faces only, sensitive to lighting/occlusion, can give
    false positives/negatives. Intended as a swappable baseline.
    """

    name = "opencv-haar-frontalface-default"
    _MAX_SIDE = 640  # detect on a downscaled copy for speed

    def __init__(self, min_size: int = 48, scale_factor: float = 1.1, min_neighbors: int = 5):
        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(path)
        if self._cascade.empty():
            raise RuntimeError("Bundled Haar cascade could not be loaded")
        self._min_size = min_size
        self._scale_factor = scale_factor
        self._min_neighbors = min_neighbors
        self._lock = threading.Lock()  # CascadeClassifier is not documented thread-safe

    def detect(self, gray: np.ndarray) -> list[FaceBox]:
        if gray.ndim != 2 or gray.dtype != np.uint8:
            raise ValueError("expected a 2-D uint8 array")
        height, width = gray.shape
        scale = min(1.0, self._MAX_SIDE / max(height, width))
        work = gray
        if scale < 1.0:
            work = cv2.resize(
                gray, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA
            )
        min_size = max(1, round(self._min_size * scale))
        with self._lock:
            found = self._cascade.detectMultiScale(
                work,
                scaleFactor=self._scale_factor,
                minNeighbors=self._min_neighbors,
                minSize=(min_size, min_size),
            )
        boxes = [
            FaceBox(
                round(x / scale), round(y / scale), round(w / scale), round(h / scale)
            )
            for x, y, w, h in found
        ]
        return sorted(boxes, key=lambda b: b.area, reverse=True)
