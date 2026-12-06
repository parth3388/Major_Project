from backend.core.errors import AppError

FACE_TO_AUDIO = {
    "Angry": "Angry",
    "Disgust": "Disgust",
    "Fear": "Fearful",
    "Happy": "Happy",
    "Neutral": "Neutral",
    "Sad": "Sad",
    "Surprise": "Surprised",
}

FACE_WEIGHT = 0.6
AUDIO_WEIGHT = 0.4


def fuse_predictions(face_result: dict, audio_result: dict) -> dict:
    face_scores = face_result["scores"]
    audio_scores = audio_result["scores"]

    combined = {
        face_emotion: FACE_WEIGHT * float(face_scores.get(face_emotion, 0.0))
        + AUDIO_WEIGHT * float(audio_scores.get(audio_emotion, 0.0))
        for face_emotion, audio_emotion in FACE_TO_AUDIO.items()
    }

    total = sum(combined.values())
    if total <= 0:
        raise AppError("Unable to calculate combined emotion scores.", code="fusion_failed")

    combined = {emotion: score / total for emotion, score in combined.items()}
    prediction = max(combined, key=combined.get)

    return {
        "prediction": prediction,
        "confidence": round(combined[prediction], 4),
        "scores": {emotion: round(score, 4) for emotion, score in combined.items()},
        "individual_predictions": {
            "face": face_result["prediction"],
            "audio": audio_result["prediction"],
        },
    }
