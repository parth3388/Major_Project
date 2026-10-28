"""Image decoding and FER+ preprocessing (pure numpy/OpenCV, in memory only).

Official reference: microsoft/FERPlus `src/img_util.py::preproc_img` (MIT).
Per image it applies (1) histogram equalisation mapping to [-1, 1],
(2) subtraction of the best-fit plane, (3) division by the standard deviation.

Known differences from Microsoft's training pipeline (their `crop_img`):
  * They crop with an affine transform (scipy.ndimage) from the FER+ annotated
    face rectangle, with random shift/scale/rotation only during training.
    We crop the detector's face box (no margin) and resize with OpenCV
    (INTER_AREA when shrinking, INTER_LINEAR when enlarging).
  * FER-2013 images are already cropped 48x48 faces; the dataset path upsamples
    them to 64x64 directly and skips face detection.
These differences are approximations and may affect accuracy; they are not
validated by the official network test vectors.
"""

from functools import lru_cache

import cv2
import numpy as np

INPUT_SIZE = 64

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class InvalidImageError(ValueError):
    """The payload is not a usable, supported, size-limited image."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _png_dimensions(data: bytes) -> tuple[int, int] | None:
    if len(data) >= 24 and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    return None


def _jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    i, n = 2, len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height = int.from_bytes(data[i + 5 : i + 7], "big")
            width = int.from_bytes(data[i + 7 : i + 9], "big")
            return width, height
        if length < 2:
            return None
        i += 2 + length
    return None


def decode_image(data: bytes, *, max_bytes: int, max_pixels: int) -> np.ndarray:
    """Decode JPEG/PNG bytes to a 2-D uint8 grayscale array, entirely in memory.

    Dimensions are read from the header *before* decoding so a tiny
    "decompression bomb" cannot allocate huge buffers.
    """
    if not data:
        raise InvalidImageError("empty_body", "Request body is empty")
    if len(data) > max_bytes:
        raise InvalidImageError("too_large", f"Image exceeds {max_bytes} bytes")
    if data.startswith(_JPEG_MAGIC):
        dims = _jpeg_dimensions(data)
    elif data.startswith(_PNG_MAGIC):
        dims = _png_dimensions(data)
    else:
        raise InvalidImageError("unsupported_format", "Only JPEG and PNG are supported")
    if dims is None or min(dims) <= 0:
        raise InvalidImageError("invalid_image", "Could not read image dimensions")
    if dims[0] * dims[1] > max_pixels:
        raise InvalidImageError("too_many_pixels", "Image resolution is too large")
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None or image.ndim != 2 or image.size == 0:
        raise InvalidImageError("invalid_image", "Image could not be decoded")
    return image


def crop_box(gray: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """Crop (x, y, w, h), clamped to the image; raises if the result is empty."""
    x, y, w, h = box
    height, width = gray.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(width, x + w), min(height, y + h)
    if x1 <= x0 or y1 <= y0:
        raise InvalidImageError("invalid_box", "Face box is outside the image")
    return gray[y0:y1, x0:x1]


def resize_to_input(gray: np.ndarray) -> np.ndarray:
    """Resize a grayscale uint8 image to 64x64."""
    if gray.ndim != 2 or gray.dtype != np.uint8:
        raise ValueError("expected a 2-D uint8 array")
    h, w = gray.shape
    interpolation = cv2.INTER_AREA if max(h, w) > INPUT_SIZE else cv2.INTER_LINEAR
    return cv2.resize(gray, (INPUT_SIZE, INPUT_SIZE), interpolation=interpolation)


@lru_cache(maxsize=1)
def _plane_basis() -> tuple[np.ndarray, np.ndarray]:
    """Design matrix A=[1, x, y] and its pseudo-inverse (as in compute_norm_mat)."""
    x, y = np.meshgrid(np.arange(INPUT_SIZE), np.arange(INPUT_SIZE))
    x, y = x.flatten(), y.flatten()
    a = np.array([x * 0 + 1, x, y]).T.astype(np.float64)
    return a, np.linalg.pinv(a)


def histogram_equalise(img: np.ndarray) -> np.ndarray:
    """Map pixels through the normalised CDF to [-1, 1] (flattened float64)."""
    flat = img.flatten()
    hist = np.bincount(flat, minlength=256)
    cdf = hist.cumsum()
    cdf = cdf * (2.0 / cdf[-1]) - 1.0
    return cdf[flat]


def fit_plane_residual(values: np.ndarray) -> np.ndarray:
    a, a_pinv = _plane_basis()
    return values - np.dot(a, np.dot(a_pinv, values))


def normalise_ferplus(img: np.ndarray) -> np.ndarray:
    """Official FER+ per-image normalisation of a 64x64 uint8 image.

    Returns float32 of shape (64, 64). A constant image yields all zeros.
    """
    if img.shape != (INPUT_SIZE, INPUT_SIZE) or img.dtype != np.uint8:
        raise ValueError("expected a 64x64 uint8 array")
    diff = fit_plane_residual(histogram_equalise(img))
    std = np.sqrt(np.dot(diff, diff) / diff.size)
    if std > 1e-6:
        diff = diff / std
    return diff.reshape(img.shape).astype(np.float32)


def to_network_input(img64: np.ndarray) -> np.ndarray:
    """(64,64) uint8 -> (1,1,64,64) float32 network tensor."""
    return normalise_ferplus(img64)[np.newaxis, np.newaxis, :, :]
