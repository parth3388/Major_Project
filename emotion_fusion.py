
import numpy as np

FACIAL_EMOTIONS = [
    "Angry",
    "Disgust",
    "Fear",
    "Happy",
    "Neutral",
    "Sad",
    "Surprise"
]

AUDIO_EMOTIONS = [
    "Neutral",
    "Calm",
    "Happy",
    "Sad",
    "Angry",
    "Fearful",
    "Disgust",
    "Surprised"
]

# Map audio categories to facial categories
AUDIO_TO_FACIAL = {
    "Angry": "Angry",
    "Disgust": "Disgust",
    "Fearful": "Fear",
    "Happy": "Happy",
    "Neutral": "Neutral",
    "Sad": "Sad",
    "Surprised": "Surprise"
}

def fuse_emotions(facial_probabilities, audio_probabilities):
    facial_scores = np.asarray(
        facial_probabilities,
        dtype=float
    )

    audio_scores = np.asarray(
        audio_probabilities,
        dtype=float
    )

    if facial_scores.shape != (7,):
        raise ValueError("Facial model must return 7 probabilities.")

    if audio_scores.shape != (8,):
        raise ValueError("Audio model must return 8 probabilities.")

    if not np.all(np.isfinite(facial_scores)) or not np.all(np.isfinite(audio_scores)):
        raise ValueError("Probabilities must contain finite values.")

    if np.any(facial_scores < 0) or np.any(audio_scores < 0):
        raise ValueError("Probabilities cannot be negative.")

    if not np.isclose(np.sum(facial_scores), 1.0, atol=0.02):
        raise ValueError("Facial probabilities must sum to approximately 1.")

    if not np.isclose(np.sum(audio_scores), 1.0, atol=0.02):
        raise ValueError("Audio probabilities must sum to approximately 1.")

    facial_scores = facial_scores / np.sum(facial_scores)
    audio_scores = audio_scores / np.sum(audio_scores)

    aligned_audio_scores = np.zeros(7)

    for index, emotion in enumerate(AUDIO_EMOTIONS):
        if emotion in AUDIO_TO_FACIAL:
            mapped_emotion = AUDIO_TO_FACIAL[emotion]
            facial_index = FACIAL_EMOTIONS.index(mapped_emotion)
            aligned_audio_scores[facial_index] = audio_scores[index]

    # Exclude Calm and renormalize the shared audio categories
    shared_total = np.sum(aligned_audio_scores)

    if shared_total == 0:
        raise ValueError("No shared audio emotion probabilities found.")

    aligned_audio_scores /= shared_total

    # Weighted probability fusion
    final_scores = (
        0.6 * facial_scores +
        0.4 * aligned_audio_scores
    )

    predicted_index = int(np.argmax(final_scores))

    return {
        "prediction": FACIAL_EMOTIONS[predicted_index],
        "confidence": float(final_scores[predicted_index]),
        "scores": {
            emotion: float(final_scores[index])
            for index, emotion in enumerate(FACIAL_EMOTIONS)
        }
    }


if __name__ == "__main__":
    # Example probabilities for testing the fusion module
    facial = np.array([0.05, 0.02, 0.03, 0.75, 0.10, 0.03, 0.02])

    audio = np.array([0.05, 0.05, 0.70, 0.05, 0.05, 0.05, 0.02, 0.03])

    result = fuse_emotions(facial, audio)

    print("\nMindPulse AI - Multimodal Fusion")
    print("--------------------------------")

    print("Combined signal category:", result["prediction"])
    print("Combined model score:", round(result["confidence"] * 100, 2), "%")

    print("\nAll combined scores:")

    for emotion, score in result["scores"].items():
        print(f"{emotion}: {score * 100:.2f}%")
