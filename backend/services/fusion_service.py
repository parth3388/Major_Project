
FACE_TO_AUDIO = {
    "Angry": "Angry",
    "Disgust": "Disgust",
    "Fear": "Fearful",
    "Happy": "Happy",
    "Neutral": "Neutral",
    "Sad": "Sad",
    "Surprise": "Surprised"
}


def fuse_predictions(face_result, audio_result):
    face_scores = face_result["scores"]
    audio_scores = audio_result["scores"]

    combined_scores = {}

    for face_emotion, audio_emotion in FACE_TO_AUDIO.items():
        face_score = float(face_scores.get(face_emotion, 0.0))
        audio_score = float(audio_scores.get(audio_emotion, 0.0))

        combined_scores[face_emotion] = (
            0.6 * face_score + 0.4 * audio_score
        )

    total = sum(combined_scores.values())

    if total <= 0:
        raise ValueError("Unable to calculate combined emotion scores")

    combined_scores = {
        emotion: score / total
        for emotion, score in combined_scores.items()
    }

    prediction = max(combined_scores, key=combined_scores.get)

    return {
        "prediction": prediction,
        "confidence": round(combined_scores[prediction], 4),
        "scores": {
            emotion: round(score, 4)
            for emotion, score in combined_scores.items()
        },
        "individual_predictions": {
            "face": face_result["prediction"],
            "audio": audio_result["prediction"]
        }
    }
