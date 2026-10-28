"""Model integrity, official test vector replay, class mapping and decisions."""

import json

import numpy as np
import pytest

from app.enums import EmotionLabel
from app.ml.visual import labels
from app.ml.visual.estimator import (
    REASON_CONTEMPT_TOP,
    REASON_DEGENERATE,
    REASON_LOW_CONFIDENCE,
    interpret_scores,
    softmax,
)
from app.ml.visual.model import (
    DEFAULT_MANIFEST,
    EmotionOnnxModel,
    ModelManifest,
    VisualModelUnavailable,
    sha256_file,
    verify_weights,
)
from tests.ml_helpers import FIXTURES, read_tensor_pb

MANIFEST = ModelManifest.load()
needs_weights = pytest.mark.skipif(
    not MANIFEST.weights_path.is_file(),
    reason="verified weights not present (see README 'Visual model weights')",
)

# Values read independently with the `onnx` package during verification.
EXPECTED_REF_SCORES = [
    5.3976, -0.41872, 0.09677, 1.33285, 0.48359, -2.52152, -2.94067, -0.99036,
]


def scores_with(top: str, top_score=5.0, other=0.0) -> np.ndarray:
    s = np.full(len(labels.MODEL_CLASSES), other, dtype=np.float64)
    s[labels.MODEL_CLASSES.index(top)] = top_score
    return s


# --- manifest / provenance ---------------------------------------------------
def test_manifest_matches_labels_and_documents_provenance():
    raw = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
    assert tuple(raw["output"]["class_order"]) == labels.MODEL_CLASSES
    assert len(raw["sha256"]) == 64
    assert raw["source"]["download_url"].startswith("https://github.com/onnx/models/")
    assert "MIT" in raw["licence"]["model"]
    assert "img_util.py" in raw["input"]["preprocessing_reference"]


@needs_weights
def test_weights_match_verified_hash_and_size():
    assert MANIFEST.weights_path.stat().st_size == 35040571
    assert sha256_file(MANIFEST.weights_path) == (
        "a2a2ba6a335a3b29c21acb6272f962bd3d47f84952aaffa03b60986e04efa61c"
    )


def test_missing_or_tampered_weights_rejected(tmp_path):
    with pytest.raises(VisualModelUnavailable):
        verify_weights(MANIFEST, tmp_path / "nope.onnx")
    fake = tmp_path / "fake.onnx"
    fake.write_bytes(b"not a model")
    with pytest.raises(VisualModelUnavailable):
        verify_weights(MANIFEST, fake)


# --- official vectors (validate the network graph, NOT our preprocessing) -----
@needs_weights
def test_onnx_runtime_reproduces_official_test_vector():
    x = read_tensor_pb(FIXTURES / "input_0.pb")
    expected = read_tensor_pb(FIXTURES / "output_0.pb")
    assert x.shape == (1, 1, 64, 64) and expected.shape == (1, 8)
    np.testing.assert_allclose(expected.reshape(-1), EXPECTED_REF_SCORES, atol=1e-4)

    model = EmotionOnnxModel()
    out = model.scores(x)
    np.testing.assert_allclose(out, expected.reshape(-1), atol=1e-4)


@needs_weights
def test_model_rejects_wrong_tensor_shape_or_dtype():
    model = EmotionOnnxModel()
    with pytest.raises(ValueError):
        model.scores(np.zeros((1, 1, 48, 48), dtype=np.float32))
    with pytest.raises(ValueError):
        model.scores(np.zeros((1, 1, 64, 64), dtype=np.float64))


# --- class mapping -----------------------------------------------------------
def test_class_mapping_is_explicit_and_excludes_contempt():
    assert labels.MODEL_CLASSES == (
        "neutral", "happiness", "surprise", "sadness", "anger", "disgust", "fear", "contempt",
    )
    assert "contempt" not in labels.CLASS_TO_LABEL
    assert labels.CLASS_TO_LABEL == {
        "neutral": EmotionLabel.NEUTRAL,
        "happiness": EmotionLabel.HAPPY,
        "surprise": EmotionLabel.SURPRISE,
        "sadness": EmotionLabel.SAD,
        "anger": EmotionLabel.ANGRY,
        "disgust": EmotionLabel.DISGUST,
        "fear": EmotionLabel.FEAR,
    }
    assert len(labels.SUPPORTED_CLASSES) == 7


@pytest.mark.parametrize("cls,label", list(labels.CLASS_TO_LABEL.items()))
def test_each_supported_class_maps_to_its_label(cls, label):
    got, conf, reason, p8, p7, contempt = interpret_scores(scores_with(cls), 0.5)
    assert got == label and reason is None
    assert conf == pytest.approx(p8[cls])


# --- probability semantics ---------------------------------------------------
def test_softmax_and_renormalisation_semantics():
    scores = np.array(EXPECTED_REF_SCORES)
    _, _, _, p8, p7, contempt = interpret_scores(scores, 0.5)
    assert sum(p8.values()) == pytest.approx(1.0)
    assert contempt == pytest.approx(p8["contempt"])
    assert set(p7) == set(labels.SUPPORTED_CLASSES)
    assert sum(p7.values()) == pytest.approx(1.0)
    for c in p7:  # p7 = p8 / (1 - contempt)
        assert p7[c] == pytest.approx(p8[c] / (1 - contempt))
    np.testing.assert_allclose(softmax(scores).sum(), 1.0)


def test_softmax_stable_for_large_scores():
    p = softmax(np.array([1000.0, 0, 0, 0, 0, 0, 0, 0]))
    assert np.isfinite(p).all() and p[0] == pytest.approx(1.0)


# --- uncertainty -------------------------------------------------------------
def test_contempt_top_is_uncertain_never_relabelled():
    label, conf, reason, p8, p7, contempt = interpret_scores(scores_with("contempt", 8.0), 0.5)
    assert label == EmotionLabel.UNCERTAIN
    assert conf is None and reason == REASON_CONTEMPT_TOP
    assert contempt > 0.9  # diagnostic preserved
    assert p7 is not None  # renormalised vector still available for diagnostics


def test_low_confidence_is_uncertain():
    label, conf, reason, *_ = interpret_scores(np.zeros(8), 0.5)  # uniform: p=0.125
    assert label == EmotionLabel.UNCERTAIN and conf is None
    assert reason == REASON_LOW_CONFIDENCE


def test_threshold_boundary():
    scores = scores_with("anger", 1.0)
    p = softmax(scores)[labels.MODEL_CLASSES.index("anger")]
    assert interpret_scores(scores, p - 1e-9)[0] == EmotionLabel.ANGRY
    assert interpret_scores(scores, p + 1e-9)[0] == EmotionLabel.UNCERTAIN


def test_non_finite_scores_are_uncertain():
    bad = scores_with("anger")
    bad[0] = np.nan
    label, conf, reason, p8, p7, _ = interpret_scores(bad, 0.5)
    assert label == EmotionLabel.UNCERTAIN and reason == REASON_DEGENERATE
    assert conf is None and p7 is None


def test_all_mass_on_contempt_does_not_divide_by_zero():
    label, conf, reason, p8, p7, contempt = interpret_scores(scores_with("contempt", 1e4), 0.5)
    assert label == EmotionLabel.UNCERTAIN
    assert p7 is None  # renormalisation impossible, so not fabricated
    assert contempt == pytest.approx(1.0)
