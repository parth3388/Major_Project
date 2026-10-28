"""POST /api/emotion/predict: authorization, consent, validation, persistence."""

import logging
import uuid

import cv2
import numpy as np
import pytest
from sqlalchemy import func, select

from app.enums import AuditAction, EmotionLabel, Modality
from app.ml.visual.detector import FaceBox
from app.ml.visual.estimator import VisualEmotionEstimator
from app.ml.visual.labels import MODEL_CLASSES
from app.ml.visual.model import EmotionOnnxModel, ModelManifest, VisualModelUnavailable
from app.ml.visual.provider import EstimatorHandle, get_estimator_handle
from app.models import AuditLog, EmotionEvent
from app.services import prediction as prediction_service
from app.models import User

needs_weights = pytest.mark.skipif(
    not ModelManifest.load().weights_path.is_file(),
    reason="verified weights not present (see README 'Visual model weights')",
)


# --- test doubles --------------------------------------------------------------
class FixedDetector:
    name = "fixed"

    def __init__(self, boxes):
        self.boxes = boxes

    def detect(self, gray):
        return list(self.boxes)


class NoFaceDetector(FixedDetector):
    def __init__(self):
        super().__init__([])


class FixedScoreModel:
    name = "fixed-score-model@test"

    def __init__(self, top: str, top_score: float, other: float = 0.0):
        s = np.full(len(MODEL_CLASSES), other, dtype=np.float64)
        s[MODEL_CLASSES.index(top)] = top_score
        self._scores = s

    def scores(self, tensor):
        return self._scores


class Handle:
    def __init__(self, estimator=None, error=None):
        self._e, self._err = estimator, error

    def get(self):
        if self._err:
            raise self._err
        return self._e


def install(client, estimator=None, error=None):
    client.app.dependency_overrides[get_estimator_handle] = lambda: Handle(estimator, error)


def stub_estimator(model, detector=None, **kw):
    return VisualEmotionEstimator(
        model, detector or FixedDetector([FaceBox(10, 10, 60, 60)]), **kw
    )


# --- helpers -------------------------------------------------------------------
def frame(w=160, h=120) -> bytes:
    img = np.random.default_rng(1).integers(0, 256, (h, w, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def active_session(client, headers) -> str:
    sid = client.post("/api/session", headers=headers).json()["id"]
    client.put(f"/api/session/{sid}/consent", json={"status": "granted"}, headers=headers)
    assert client.post(f"/api/session/{sid}/start", headers=headers).status_code == 200
    return sid


def predict(client, headers, sid, body=None, content_type="image/jpeg"):
    return client.post(
        "/api/emotion/predict",
        params={"session_id": sid},
        content=frame() if body is None else body,
        headers={**headers, "Content-Type": content_type},
    )


def events(db, sid=None):
    q = select(EmotionEvent)
    if sid:
        q = q.where(EmotionEvent.session_id == uuid.UUID(sid))
    db.expire_all()
    return list(db.scalars(q))


def audit_actions(db, sid):
    q = select(AuditLog.action).where(AuditLog.session_id == uuid.UUID(sid))
    return list(db.scalars(q.order_by(AuditLog.occurred_at)))


# --- valid inference -------------------------------------------------------------
def test_confident_prediction_returns_and_stores_derived_event(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    r = predict(client, alice, sid)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["label"] == "happy" and body["uncertain"] is False
    assert body["modality"] == "visual"
    assert body["face_detected"] and body["face_box"] == {"x": 10, "y": 10, "w": 60, "h": 60}
    assert sum(body["probabilities"].values()) == pytest.approx(1.0)
    assert sum(body["supported_probabilities"].values()) == pytest.approx(1.0)
    assert "disclaimer" in body and "diagnosis" in body["disclaimer"]

    stored = events(db, sid)
    assert len(stored) == 1
    ev = stored[0]
    assert ev.modality == Modality.VISUAL and ev.label == EmotionLabel.HAPPY
    assert ev.confidence == pytest.approx(body["confidence"])
    assert str(ev.id) == body["event_id"]
    # history API shows the stored derived event (and nothing else about the frame)
    hist = client.get(f"/api/session/{sid}/history", headers=alice).json()
    assert hist["total"] == 1 and set(hist["items"][0]) == {
        "id", "timestamp", "modality", "label", "confidence",
    }


@needs_weights
def test_real_model_end_to_end_with_stub_detector(client, alice, db):
    install(client, stub_estimator(EmotionOnnxModel()))
    sid = active_session(client, alice)
    r = predict(client, alice, sid)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["model"].startswith("emotion-ferplus-8@")
    assert set(body["probabilities"]) == set(MODEL_CLASSES)
    assert sum(body["probabilities"].values()) == pytest.approx(1.0)
    assert body["latency_ms"] > 0
    assert len(events(db, sid)) == 1


# --- uncertainty --------------------------------------------------------------------
def test_low_confidence_is_stored_as_uncertain_without_confidence(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("anger", 0.0)))  # uniform scores
    sid = active_session(client, alice)
    body = predict(client, alice, sid).json()
    assert body["uncertain"] and body["label"] == "uncertain"
    assert body["reason"] == "low_confidence" and body["confidence"] is None
    ev = events(db, sid)[0]
    assert ev.label == EmotionLabel.UNCERTAIN and ev.confidence is None


def test_contempt_top_returns_uncertain_and_keeps_diagnostic(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("contempt", 8.0)))
    sid = active_session(client, alice)
    body = predict(client, alice, sid).json()
    assert body["label"] == "uncertain" and body["reason"] == "contempt_top"
    assert body["contempt_probability"] > 0.9
    assert events(db, sid)[0].label == EmotionLabel.UNCERTAIN


def test_no_face_is_explicit_uncertain_and_stored(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0), NoFaceDetector()))
    sid = active_session(client, alice)
    r = predict(client, alice, sid)
    assert r.status_code == 200
    body = r.json()
    assert body["face_detected"] is False and body["reason"] == "no_face"
    assert body["label"] == "uncertain" and body["probabilities"] is None
    assert events(db, sid)[0].confidence is None


def test_real_haar_on_non_face_frame_reports_no_face(client, alice):
    from app.ml.visual.detector import HaarFaceDetector

    install(client, stub_estimator(FixedScoreModel("happiness", 6.0), HaarFaceDetector()))
    sid = active_session(client, alice)
    assert predict(client, alice, sid).json()["reason"] == "no_face"


# --- invalid input -------------------------------------------------------------------
@pytest.mark.parametrize(
    "body,ctype,status,code",
    [
        (b"", "image/jpeg", 422, "empty_body"),
        (b"definitely not an image", "image/jpeg", 422, "unsupported_format"),
        (b"\xff\xd8\xff\xe0 broken", "image/jpeg", 422, "invalid_image"),
        (None, "text/plain", 415, None),
        (None, "application/json", 415, None),
    ],
)
def test_invalid_frames_rejected_without_events(client, alice, db, body, ctype, status, code):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    r = predict(client, alice, sid, body=body, content_type=ctype)
    assert r.status_code == status, r.text
    if code:
        assert r.json()["detail"]["code"] == code
    assert events(db, sid) == []


def test_oversized_frame_rejected(client, alice, db, settings):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    big = b"\xff\xd8\xff" + b"\x00" * (settings.visual_max_frame_bytes + 1)
    assert predict(client, alice, sid, body=big).status_code == 413
    assert events(db, sid) == []


def test_invalid_session_id_rejected(client, alice):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    r = client.post(
        "/api/emotion/predict",
        params={"session_id": "nope"},
        content=frame(),
        headers={**alice, "Content-Type": "image/jpeg"},
    )
    assert r.status_code == 422


# --- authentication / authorization ---------------------------------------------------
def test_requires_authentication(client, alice):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    r = client.post(
        "/api/emotion/predict",
        params={"session_id": sid},
        content=frame(),
        headers={"Content-Type": "image/jpeg"},
    )
    assert r.status_code == 401


def test_cannot_predict_into_another_users_session(client, alice, bob, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    assert predict(client, bob, sid).status_code == 403
    assert events(db, sid) == []
    assert AuditAction.ACCESS_DENIED in audit_actions(db, sid)


def test_admin_cannot_predict_into_another_users_session(client, alice, bob, db):
    from app.enums import Role

    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    admin = db.scalar(select(User).where(User.email == "bob@example.com"))
    admin.role = Role.ADMIN
    db.commit()
    assert predict(client, bob, sid).status_code == 403


def test_unknown_session_404(client, alice):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    assert predict(client, alice, str(uuid.uuid4())).status_code == 404


def test_deleted_session_404(client, alice):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    client.delete(f"/api/session/{sid}", headers=alice)
    assert predict(client, alice, sid).status_code == 404


# --- consent / session state ------------------------------------------------------------
def test_no_consent_blocks_prediction_and_is_audited(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = client.post("/api/session", headers=alice).json()["id"]  # consent pending
    assert predict(client, alice, sid).status_code == 403
    assert events(db, sid) == []
    assert AuditAction.PREDICTION_DENIED in audit_actions(db, sid)


def test_consent_granted_but_not_started_is_409(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = client.post("/api/session", headers=alice).json()["id"]
    client.put(f"/api/session/{sid}/consent", json={"status": "granted"}, headers=alice)
    assert predict(client, alice, sid).status_code == 409
    assert events(db, sid) == []


def test_stopped_session_rejects_predictions(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    assert predict(client, alice, sid).status_code == 200
    client.post(f"/api/session/{sid}/stop", headers=alice)
    assert predict(client, alice, sid).status_code == 409
    assert len(events(db, sid)) == 1


def test_consent_withdrawal_blocks_further_predictions(client, alice, db):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    assert predict(client, alice, sid).status_code == 200
    client.put(f"/api/session/{sid}/consent", json={"status": "withdrawn"}, headers=alice)
    r = predict(client, alice, sid)
    assert r.status_code == 403
    assert len(events(db, sid)) == 1  # nothing new stored


def test_consent_withdrawn_during_processing_prevents_storage(client, alice, db):
    """Race: authorised at the gate, consent withdrawn before the event is stored."""
    from fastapi import HTTPException

    sid = active_session(client, alice)
    user = db.scalar(select(User).where(User.email == "alice@example.com"))
    session = prediction_service.authorize_prediction(db, uuid.UUID(sid), user)
    estimate = stub_estimator(FixedScoreModel("happiness", 6.0)).estimate_frame(frame())

    client.put(f"/api/session/{sid}/consent", json={"status": "withdrawn"}, headers=alice)

    with pytest.raises(HTTPException) as exc:
        prediction_service.store_visual_event(db, session, user, estimate)
    assert exc.value.status_code == 403
    assert events(db, sid) == []


# --- model availability ----------------------------------------------------------------------
def test_missing_model_returns_503_after_authorization(client, alice, bob):
    install(client, error=VisualModelUnavailable("weights missing"))
    sid = active_session(client, alice)
    r = predict(client, alice, sid)
    assert r.status_code == 503
    assert "weights" not in r.text.lower()  # no internal path/detail leaked
    assert predict(client, bob, sid).status_code == 403  # authz still wins


# --- privacy ----------------------------------------------------------------------------------
def test_frame_bytes_not_logged_or_persisted(client, alice, db, caplog, engine):
    install(client, stub_estimator(FixedScoreModel("happiness", 6.0)))
    sid = active_session(client, alice)
    data = frame()
    with caplog.at_level(logging.DEBUG):
        assert predict(client, alice, sid, body=data).status_code == 200
    needle = data[:64]
    assert all(needle not in str(r.getMessage()).encode("latin-1", "ignore") for r in caplog.records)
    # Only the existing derived columns exist on emotion_events: no blob/probability column.
    cols = {c.name for c in EmotionEvent.__table__.columns}
    assert cols == {"id", "session_id", "timestamp", "modality", "label", "confidence"}
    assert db.scalar(select(func.count()).select_from(EmotionEvent)) == 1
