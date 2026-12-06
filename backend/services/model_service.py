
from pathlib import Path
from io import BytesIO

import cv2
import numpy as np
import tensorflow as tf
import librosa
import joblib

ROOT_DIR = Path(__file__).resolve().parents[2]

FACE_MODEL_PATH = ROOT_DIR / "emotion_model.keras"
AUDIO_MODEL_PATH = ROOT_DIR / "audio_emotion_model.pkl"

if not FACE_MODEL_PATH.exists():
    raise FileNotFoundError(f"Face model not found: {FACE_MODEL_PATH}")

if not AUDIO_MODEL_PATH.exists():
    raise FileNotFoundError(f"Audio model not found: {AUDIO_MODEL_PATH}")

emotion_model = tf.keras.models.load_model(str(FACE_MODEL_PATH))
audio_model = joblib.load(AUDIO_MODEL_PATH)

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

FACE_EMOTIONS = [
    "Angry", "Disgust", "Fear", "Happy",
    "Neutral", "Sad", "Surprise"
]

AUDIO_EMOTIONS = [
    "Neutral", "Calm", "Happy", "Sad",
    "Angry", "Fearful", "Disgust", "Surprised"
]


def predict_face(image_bytes: bytes):
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if frame is None:
        raise ValueError("Invalid image file")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )

    if len(faces) == 0:
        raise ValueError("No face detected")

    x, y, w, h = max(faces, key=lambda face: face[2] * face[3])

    face = gray[y:y + h, x:x + w]
    face = cv2.resize(face, (48, 48))
    face = face.astype("float32") / 255.0
    face = np.expand_dims(face, axis=(0, -1))

    predictions = emotion_model.predict(face, verbose=0)[0]

    if len(predictions) != len(FACE_EMOTIONS):
        raise ValueError("Face model output does not match emotion classes")

    index = int(np.argmax(predictions))

    return {
        "prediction": FACE_EMOTIONS[index],
        "confidence": round(float(predictions[index]), 4),
        "scores": {
            emotion: round(float(score), 4)
            for emotion, score in zip(FACE_EMOTIONS, predictions)
        }
    }


def extract_audio_features(audio_bytes: bytes):
    try:
        audio, sample_rate = librosa.load(
            BytesIO(audio_bytes),
            sr=22050,
            mono=True
        )
    except Exception as error:
        raise ValueError(f"Could not read audio file: {error}")

    if len(audio) < 11025:
        raise ValueError("Audio must be at least 0.5 seconds long")

    mfcc = librosa.feature.mfcc(y=audio, sr=sample_rate, n_mfcc=13)
    zcr = librosa.feature.zero_crossing_rate(y=audio)
    rms = librosa.feature.rms(y=audio)
    centroid = librosa.feature.spectral_centroid(
        y=audio,
        sr=sample_rate
    )

    features = np.concatenate([
        mfcc.mean(axis=1),
        mfcc.std(axis=1),
        zcr.mean(axis=1),
        zcr.std(axis=1),
        rms.mean(axis=1),
        rms.std(axis=1),
        centroid.mean(axis=1),
        centroid.std(axis=1)
    ])

    if features.shape[0] != 32:
        raise ValueError("Audio feature extraction produced an unexpected shape")

    return features.reshape(1, -1)


def predict_audio(audio_bytes: bytes):
    features = extract_audio_features(audio_bytes)

    prediction = int(audio_model.predict(features)[0])
    probabilities = audio_model.predict_proba(features)[0]

    if prediction < 0 or prediction >= len(AUDIO_EMOTIONS):
        raise ValueError("Audio model returned an unknown emotion class")

    model_classes = [int(value) for value in audio_model.classes_]

    scores = {
        AUDIO_EMOTIONS[class_index]: round(float(probability), 4)
        for class_index, probability in zip(model_classes, probabilities)
    }

    return {
        "prediction": AUDIO_EMOTIONS[prediction],
        "confidence": round(float(probabilities[model_classes.index(prediction)]), 4),
        "scores": scores
    }
