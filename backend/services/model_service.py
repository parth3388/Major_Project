"""Face and audio emotion inference.

Heavy ML libraries and model files are loaded lazily on first use, so the API
(auth, history, etc.) starts instantly and works even where TensorFlow is not
installed. In that case prediction endpoints answer 503 with a clear message.
"""
import threading
from io import BytesIO
from pathlib import Path

from backend.core.config import get_settings
from backend.core.errors import AppError, ServiceUnavailableError

FACE_EMOTIONS = ["Angry", "Disgust", "Fear", "Happy", "Neutral", "Sad", "Surprise"]
AUDIO_EMOTIONS = ["Neutral", "Calm", "Happy", "Sad", "Angry", "Fearful", "Disgust", "Surprised"]


class InvalidInputError(AppError):
    status_code = 422
    code = "invalid_input"


_lock = threading.Lock()
_face = None  # (cv2, np, keras_model, cascade)
_audio = None  # (librosa, np, sklearn_model)


def _load_face():
    global _face
    with _lock:
        if _face is None:
            try:
                import cv2
                import numpy as np
                import tensorflow as tf
            except ImportError as error:
                raise ServiceUnavailableError(
                    "Face analysis is unavailable: ML dependencies are not installed "
                    "(pip install -r backend/requirements-ml.txt).",
                    code="ml_unavailable",
                ) from error
            path = Path(get_settings().face_model_path)
            if not path.exists():
                raise ServiceUnavailableError(f"Face model file not found: {path.name}", code="model_missing")
            model = tf.keras.models.load_model(str(path))
            cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            _face = (cv2, np, model, cascade)
    return _face


def _load_audio():
    global _audio
    with _lock:
        if _audio is None:
            try:
                import joblib
                import librosa
                import numpy as np
            except ImportError as error:
                raise ServiceUnavailableError(
                    "Voice analysis is unavailable: ML dependencies are not installed "
                    "(pip install -r backend/requirements-ml.txt).",
                    code="ml_unavailable",
                ) from error
            path = Path(get_settings().audio_model_path)
            if not path.exists():
                raise ServiceUnavailableError(f"Audio model file not found: {path.name}", code="model_missing")
            _audio = (librosa, np, joblib.load(path))
    return _audio


def predict_face(image_bytes: bytes) -> dict:
    cv2, np, model, cascade = _load_face()

    frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise InvalidInputError("That file is not a valid image.")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
    if len(faces) == 0:
        raise InvalidInputError("No face detected. Face the camera in good lighting and try again.")

    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    face = cv2.resize(gray[y : y + h, x : x + w], (48, 48)).astype("float32") / 255.0
    probs = model.predict(np.expand_dims(face, axis=(0, -1)), verbose=0)[0]

    if len(probs) != len(FACE_EMOTIONS):
        raise AppError("Face model output does not match the expected classes.", code="model_mismatch")

    index = int(np.argmax(probs))
    return {
        "prediction": FACE_EMOTIONS[index],
        "confidence": round(float(probs[index]), 4),
        "scores": {e: round(float(p), 4) for e, p in zip(FACE_EMOTIONS, probs)},
    }


def _audio_features(audio_bytes: bytes):
    librosa, np, _ = _load_audio()
    try:
        audio, rate = librosa.load(BytesIO(audio_bytes), sr=22050, mono=True)
    except Exception as error:  # librosa/soundfile raise many types for bad input
        raise InvalidInputError("Could not read that audio file. Please upload a valid WAV recording.") from error
    if len(audio) < 11025:
        raise InvalidInputError("Audio must be at least 0.5 seconds long.")

    mfcc = librosa.feature.mfcc(y=audio, sr=rate, n_mfcc=13)
    zcr = librosa.feature.zero_crossing_rate(y=audio)
    rms = librosa.feature.rms(y=audio)
    centroid = librosa.feature.spectral_centroid(y=audio, sr=rate)
    features = np.concatenate(
        [m(axis=1) for block in (mfcc, zcr, rms, centroid) for m in (block.mean, block.std)]
    )
    if features.shape[0] != 32:
        raise AppError("Audio feature extraction produced an unexpected shape.", code="model_mismatch")
    return features.reshape(1, -1)


def predict_audio(audio_bytes: bytes) -> dict:
    _, _, model = _load_audio()
    features = _audio_features(audio_bytes)

    prediction = int(model.predict(features)[0])
    probs = model.predict_proba(features)[0]
    classes = [int(c) for c in model.classes_]
    if not 0 <= prediction < len(AUDIO_EMOTIONS):
        raise AppError("Audio model returned an unknown class.", code="model_mismatch")

    return {
        "prediction": AUDIO_EMOTIONS[prediction],
        "confidence": round(float(probs[classes.index(prediction)]), 4),
        "scores": {AUDIO_EMOTIONS[c]: round(float(p), 4) for c, p in zip(classes, probs)},
    }
