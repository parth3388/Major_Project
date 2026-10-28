"""Evaluation utilities, tested on synthetic data only (no dataset available)."""

import csv

import numpy as np
import pytest

from app.ml.visual import evaluate as ev
from app.ml.visual.detector import FaceBox
from app.ml.visual.estimator import VisualEmotionEstimator
from app.ml.visual.labels import MODEL_CLASSES
from app.ml.visual.model import ModelManifest, EmotionOnnxModel


def test_confusion_and_metrics_hand_computed():
    y_true = [0, 0, 0, 1, 1, 2]
    y_pred = [0, 0, 1, 1, ev.ABSTAIN, 2]
    cm = ev.confusion_matrix(y_true, y_pred, 3)
    assert cm.tolist() == [[2, 1, 0, 0], [0, 1, 0, 1], [0, 0, 1, 0]]
    rep = ev.classification_report(y_true, y_pred, 3)
    names = [c.value for c in ev.FER2013_CLASSES]
    c0, c1 = rep["per_class"][names[0]], rep["per_class"][names[1]]
    assert c0["precision"] == pytest.approx(1.0) and c0["recall"] == pytest.approx(2 / 3)
    assert c1["precision"] == pytest.approx(0.5) and c1["recall"] == pytest.approx(0.5)
    assert rep["coverage"] == pytest.approx(5 / 6)  # 1 abstained of 6
    assert rep["accuracy_over_all"] == pytest.approx(4 / 6)
    assert rep["accuracy_over_covered"] == pytest.approx(4 / 5)


def test_empty_and_degenerate_inputs_do_not_crash():
    rep = ev.classification_report([], [], 7)
    assert rep["n"] == 0 and rep["macro_f1"] == 0.0
    assert ev.latency_summary([]) == {}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["emotion", "pixels", "Usage"])
        w.writerows(rows)


def pixels(seed):
    return " ".join(map(str, np.random.default_rng(seed).integers(0, 256, 2304)))


def test_csv_loader_filters_usage_and_validates(tmp_path):
    p = tmp_path / "fer.csv"
    write_csv(p, [[3, pixels(1), "Training"], [4, pixels(2), "PrivateTest"], [0, pixels(3), "PrivateTest"]])
    out = list(ev.load_fer2013_csv(p, "PrivateTest"))
    assert [label for _, label in out] == [4, 0]
    assert out[0][0].shape == (48, 48) and out[0][0].dtype == np.uint8

    bad = tmp_path / "bad.csv"
    write_csv(bad, [[3, "1 2 3", "PrivateTest"]])
    with pytest.raises(ValueError):
        list(ev.load_fer2013_csv(bad, "PrivateTest"))
    write_csv(bad, [[9, pixels(1), "PrivateTest"]])
    with pytest.raises(ValueError):
        list(ev.load_fer2013_csv(bad, "PrivateTest"))
    bad.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError):
        list(ev.load_fer2013_csv(bad, "PrivateTest"))


class _ByLabelModel:
    """Scores strongly favour class named by the image's mean intensity bucket."""

    name = "synthetic@test"

    def scores(self, tensor):
        s = np.zeros(8)
        s[1] = 6.0  # happiness, always
        return s


class _NoDetector:
    name = "none"

    def detect(self, gray):
        return []


def test_evaluate_pipeline_on_synthetic_samples():
    est = VisualEmotionEstimator(_ByLabelModel(), _NoDetector(), min_confidence=0.5)
    samples = [(np.zeros((48, 48), np.uint8), 3)] * 3 + [(np.zeros((48, 48), np.uint8), 0)] * 1
    res = ev.evaluate(iter(samples), est)
    assert res["n_samples"] == 4
    happy = res["with_uncertainty_gate"]["per_class"]["happy"]
    assert happy["recall"] == pytest.approx(1.0)
    assert happy["precision"] == pytest.approx(3 / 4)
    assert res["latency_model_path_ms"]["n"] == 4
    assert res["uncertain_reasons"] == {}


def test_evaluate_counts_uncertain_as_abstention():
    class Flat:
        name = "flat"

        def scores(self, tensor):
            return np.zeros(8)  # uniform -> low_confidence

    est = VisualEmotionEstimator(Flat(), _NoDetector(), min_confidence=0.5)
    res = ev.evaluate(iter([(np.zeros((48, 48), np.uint8), 3)] * 2), est)
    assert res["with_uncertainty_gate"]["coverage"] == 0.0
    assert res["uncertain_reasons"] == {"low_confidence": 2}
    assert res["forced_choice_argmax7"]["coverage"] == 1.0  # forced choice ignores gate


@pytest.mark.skipif(
    not ModelManifest.load().weights_path.is_file(), reason="weights not present"
)
def test_real_model_dataset_path_runs_without_detector():
    est = VisualEmotionEstimator(EmotionOnnxModel(), _NoDetector())
    img = np.random.default_rng(0).integers(0, 256, (48, 48), dtype=np.uint8)
    e = est.estimate_cropped_face(img)
    assert e.face_box is None and e.probabilities is not None
    assert sum(e.probabilities.values()) == pytest.approx(1.0)
    assert set(e.probabilities) == set(MODEL_CLASSES)
