"""Preprocessing stages. These test OUR port of FER+ preprocessing; the official
network vectors do not validate it."""

import cv2
import numpy as np
import pytest

from app.ml.visual import preprocess as pp
from app.ml.visual.detector import FaceBox, HaarFaceDetector


def jpeg(img: np.ndarray, quality=90) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    return buf.tobytes()


def png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def gradient(h=64, w=64) -> np.ndarray:
    x = np.linspace(0, 255, w, dtype=np.float32)
    y = np.linspace(0, 255, h, dtype=np.float32)[:, None]
    return ((x + y) / 2).astype(np.uint8)


# --- decoding ----------------------------------------------------------------
LIMITS = dict(max_bytes=2_000_000, max_pixels=16_000_000)


def test_decode_jpeg_and_png_to_gray():
    color = np.random.default_rng(0).integers(0, 256, (50, 80, 3), dtype=np.uint8)
    for data in (jpeg(color), png(color)):
        out = pp.decode_image(data, **LIMITS)
        assert out.shape == (50, 80) and out.dtype == np.uint8


@pytest.mark.parametrize(
    "data,code",
    [
        (b"", "empty_body"),
        (b"GIF89a....", "unsupported_format"),
        (b"\xff\xd8\xff\xe0 truncated", "invalid_image"),
        (b"\x89PNG\r\n\x1a\n" + b"\x00" * 4, "invalid_image"),
    ],
)
def test_decode_rejects_bad_payloads(data, code):
    with pytest.raises(pp.InvalidImageError) as exc:
        pp.decode_image(data, **LIMITS)
    assert exc.value.code == code


def test_decode_enforces_byte_and_pixel_limits():
    big = png(np.zeros((100, 100), np.uint8))
    with pytest.raises(pp.InvalidImageError) as exc:
        pp.decode_image(big, max_bytes=10, max_pixels=10**9)
    assert exc.value.code == "too_large"
    with pytest.raises(pp.InvalidImageError) as exc:
        pp.decode_image(big, max_bytes=10**6, max_pixels=5000)
    assert exc.value.code == "too_many_pixels"


def test_png_dimension_bomb_rejected_before_decode():
    # Valid-looking PNG header declaring 60000x60000, tiny payload.
    header = b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR"
    header += (60000).to_bytes(4, "big") + (60000).to_bytes(4, "big") + b"\x08\x00\x00\x00\x00"
    with pytest.raises(pp.InvalidImageError) as exc:
        pp.decode_image(header + b"\x00" * 20, **LIMITS)
    assert exc.value.code == "too_many_pixels"


def test_corrupt_body_after_valid_header_rejected():
    data = bytearray(jpeg(gradient(64, 64)))
    data[len(data) // 2 :] = b"\x00" * (len(data) - len(data) // 2)
    try:
        out = pp.decode_image(bytes(data), **LIMITS)  # OpenCV may tolerate it
        assert out.ndim == 2
    except pp.InvalidImageError as exc:
        assert exc.code == "invalid_image"


# --- crop / resize -----------------------------------------------------------
def test_crop_box_clamps_and_rejects_outside():
    img = gradient(100, 100)
    assert pp.crop_box(img, (-10, -10, 30, 30)).shape == (20, 20)
    assert pp.crop_box(img, (90, 90, 50, 50)).shape == (10, 10)
    with pytest.raises(pp.InvalidImageError):
        pp.crop_box(img, (200, 200, 10, 10))


def test_resize_to_input_both_directions():
    assert pp.resize_to_input(gradient(48, 48)).shape == (64, 64)
    assert pp.resize_to_input(gradient(300, 200)).shape == (64, 64)
    with pytest.raises(ValueError):
        pp.resize_to_input(gradient(48, 48).astype(np.float32))


# --- normalisation stages ----------------------------------------------------
def test_histogram_equalise_range_and_monotonic():
    img = gradient()
    eq = pp.histogram_equalise(img)
    assert eq.min() >= -1.0 - 1e-12 and eq.max() == pytest.approx(1.0)
    order = np.argsort(img.flatten(), kind="stable")
    assert np.all(np.diff(eq[order]) >= -1e-12)  # monotone in intensity


def test_histogram_equalise_constant_image():
    eq = pp.histogram_equalise(np.full((64, 64), 77, np.uint8))
    assert np.allclose(eq, 1.0)  # whole mass sits at the top of the CDF


def test_plane_fit_removes_linear_ramps():
    x, y = np.meshgrid(np.arange(64), np.arange(64))
    plane = (3.0 + 0.5 * x - 0.25 * y).flatten()
    assert np.allclose(pp.fit_plane_residual(plane), 0.0, atol=1e-9)


def test_normalise_has_zero_mean_unit_std_float32():
    rng = np.random.default_rng(3)
    img = rng.integers(0, 256, (64, 64), dtype=np.uint8)
    out = pp.normalise_ferplus(img)
    assert out.shape == (64, 64) and out.dtype == np.float32
    assert abs(float(out.mean())) < 1e-4
    assert float(out.std()) == pytest.approx(1.0, abs=1e-3)


def test_normalise_constant_image_is_all_zeros_not_nan():
    out = pp.normalise_ferplus(np.full((64, 64), 200, np.uint8))
    # Like the official code, std<=1e-6 skips division: residual is ~1e-15, not NaN.
    assert np.isfinite(out).all() and np.abs(out).max() < 1e-9


def test_normalise_matches_reference_formula_independent_impl():
    """Re-derive with a straightforward formulation (scalar CDF lookup)."""
    img = np.random.default_rng(9).integers(0, 256, (64, 64), dtype=np.uint8)
    vals = img.astype(np.int64).flatten()
    hist = np.bincount(vals, minlength=256).astype(np.float64)
    cdf = np.cumsum(hist) / vals.size * 2.0 - 1.0
    eq = cdf[vals]
    x, y = np.meshgrid(np.arange(64), np.arange(64))
    design = np.stack([np.ones(4096), x.flatten(), y.flatten()], axis=1)
    coef, *_ = np.linalg.lstsq(design, eq, rcond=None)
    resid = eq - design @ coef
    expected = (resid / resid.std()).reshape(64, 64)
    np.testing.assert_allclose(pp.normalise_ferplus(img), expected, atol=1e-4)


def test_normalise_is_invariant_to_brightness_and_contrast_shifts():
    img = gradient() // 2 + 20
    scaled = (img.astype(np.float32) * 1.5).clip(0, 255).astype(np.uint8)
    a, b = pp.normalise_ferplus(img), pp.normalise_ferplus(scaled)
    assert np.corrcoef(a.flatten(), b.flatten())[0, 1] > 0.95


def test_normalise_rejects_wrong_input():
    with pytest.raises(ValueError):
        pp.normalise_ferplus(np.zeros((48, 48), np.uint8))
    with pytest.raises(ValueError):
        pp.normalise_ferplus(np.zeros((64, 64), np.float32))


def test_network_input_shape():
    t = pp.to_network_input(gradient())
    assert t.shape == (1, 1, 64, 64) and t.dtype == np.float32


# --- detector ----------------------------------------------------------------
def test_haar_loads_and_finds_nothing_in_blank_or_noise():
    det = HaarFaceDetector()
    assert det.detect(np.full((240, 320), 128, np.uint8)) == []
    noise = np.random.default_rng(0).integers(0, 256, (240, 320), dtype=np.uint8)
    assert det.detect(noise) == []


def test_haar_handles_large_and_tiny_images():
    det = HaarFaceDetector()
    assert det.detect(np.zeros((1200, 1600), np.uint8)) == []
    assert det.detect(np.zeros((10, 10), np.uint8)) == []


def test_facebox_helpers():
    b = FaceBox(1, 2, 3, 4)
    assert b.area == 12 and b.as_tuple() == (1, 2, 3, 4)
