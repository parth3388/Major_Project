import pytest

from backend.services import model_service
from backend.tests.conftest import SIGNUP

FACE = {
    "prediction": "Happy",
    "confidence": 0.9,
    "scores": {"Angry": 0.01, "Disgust": 0.0, "Fear": 0.01, "Happy": 0.9, "Neutral": 0.05, "Sad": 0.02, "Surprise": 0.01},
}
AUDIO = {
    "prediction": "Sad",
    "confidence": 0.6,
    "scores": {"Neutral": 0.1, "Calm": 0.1, "Happy": 0.1, "Sad": 0.6, "Angry": 0.02, "Fearful": 0.03, "Disgust": 0.02, "Surprised": 0.03},
}


@pytest.fixture
def fake_models(monkeypatch):
    monkeypatch.setattr(model_service, "predict_face", lambda b: FACE)
    monkeypatch.setattr(model_service, "predict_audio", lambda b: AUDIO)


def _face(client):
    return client.post("/api/predict/face", files={"file": ("f.jpg", b"img", "image/jpeg")})


def test_endpoints_require_auth(client):
    for method, url in [("get", "/api/analyses"), ("get", "/api/analyses/stats"), ("delete", "/api/analyses/1")]:
        assert getattr(client, method)(url).status_code == 401
    assert _face(client).status_code == 401


def test_predict_saves_and_lists(signed_in, fake_models):
    r = _face(signed_in)
    assert r.status_code == 200 and r.json()["prediction"] == "Happy" and r.json()["kind"] == "face"
    signed_in.post("/api/predict/audio", files={"file": ("a.wav", b"aud", "audio/wav")})
    page = signed_in.get("/api/analyses").json()
    assert page["total"] == 2 and [i["kind"] for i in page["items"]] == ["voice", "face"]
    assert signed_in.get("/api/analyses?kind=face").json()["total"] == 1


def test_multimodal_fuses_and_stores_details(signed_in, fake_models):
    r = signed_in.post(
        "/api/predict/multimodal",
        files={"face_file": ("f.jpg", b"img", "image/jpeg"), "audio_file": ("a.wav", b"aud", "audio/wav")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "multimodal"
    assert body["details"]["individual_predictions"] == {"face": "Happy", "audio": "Sad"}
    assert abs(sum(body["scores"].values()) - 1) < 0.01


def test_empty_upload_rejected(signed_in, fake_models):
    r = signed_in.post("/api/predict/face", files={"file": ("f.jpg", b"", "image/jpeg")})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_input"


def test_missing_model_file_returns_503(signed_in, monkeypatch):
    from backend.core.config import get_settings

    monkeypatch.setattr(model_service, "_face", None)
    monkeypatch.setattr(get_settings(), "face_model_path", "does-not-exist.keras")
    r = _face(signed_in)
    assert r.status_code == 503 and r.json()["error"]["code"] == "model_missing"


def test_invalid_image_is_rejected_cleanly(signed_in):
    # Real model loaded (when ML deps exist): garbage bytes must give 422, not a crash.
    r = signed_in.post("/api/predict/face", files={"file": ("f.jpg", b"not an image", "image/jpeg")})
    assert r.status_code in (422, 503)


def test_pagination_stats_delete_and_isolation(signed_in, fake_models):
    for _ in range(3):
        _face(signed_in)
    page = signed_in.get("/api/analyses?page_size=2&page=2").json()
    assert len(page["items"]) == 1 and page["pages"] == 2 and page["total"] == 3
    stats = signed_in.get("/api/analyses/stats").json()
    assert stats["total"] == 3 and stats["top_emotion"] == "Happy" and stats["by_kind"] == {"face": 3}

    other = signed_in.__class__(signed_in.app, headers={"X-Requested-With": "MindPulse"})
    other.post("/api/auth/signup", json={**SIGNUP, "email": "other@example.com"})
    victim = signed_in.get("/api/analyses").json()["items"][0]["id"]
    assert other.delete(f"/api/analyses/{victim}").status_code == 404  # can't touch others' data
    assert other.get("/api/analyses").json()["total"] == 0

    assert signed_in.delete(f"/api/analyses/{victim}").status_code == 204
    assert signed_in.get("/api/analyses").json()["total"] == 2


def test_health(client):
    assert client.get("/api/health").json() == {"status": "healthy", "database": "ok"}
