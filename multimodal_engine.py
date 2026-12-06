
import cv2
import numpy as np
import sounddevice as sd
import librosa
import joblib
import tensorflow as tf

from emotion_fusion import fuse_emotions

# Load trained models
face_model = tf.keras.models.load_model("emotion_model.keras")
audio_model = joblib.load("audio_emotion_model.pkl")

# Load face detector
face_detector = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

FACIAL_EMOTIONS = [
    "Angry", "Disgust", "Fear", "Happy",
    "Neutral", "Sad", "Surprise"
]

AUDIO_EMOTIONS = [
    "Neutral", "Calm", "Happy", "Sad",
    "Angry", "Fearful", "Disgust", "Surprised"
]

SAMPLE_RATE = 22050
DURATION = 5


def predict_facial_emotion():
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        raise RuntimeError("Could not open webcam.")

    try:
        print("\nLooking for a face...")

        while True:
            success, frame = camera.read()

            if not success:
                raise RuntimeError("Could not read webcam frame.")

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            faces = face_detector.detectMultiScale(
                gray,
                scaleFactor=1.3,
                minNeighbors=5,
                minSize=(50, 50)
            )

            cv2.imshow("MindPulse AI - Face Capture", frame)

            if len(faces) > 0:
                x, y, w, h = max(
                    faces,
                    key=lambda face: face[2] * face[3]
                )

                face = gray[y:y+h, x:x+w]
                face = cv2.resize(face, (48, 48))
                face = face.astype("float32") / 255.0
                face = np.expand_dims(face, axis=(0, -1))

                probabilities = face_model.predict(
                    face,
                    verbose=0
                )[0]

                return probabilities

            if cv2.waitKey(1) & 0xFF == ord("q"):
                raise KeyboardInterrupt("Face capture cancelled.")

    finally:
        camera.release()
        cv2.destroyAllWindows()


def extract_audio_features(audio):
    mfcc = librosa.feature.mfcc(
        y=audio,
        sr=SAMPLE_RATE,
        n_mfcc=13
    )

    zcr = librosa.feature.zero_crossing_rate(y=audio)
    rms = librosa.feature.rms(y=audio)

    centroid = librosa.feature.spectral_centroid(
        y=audio,
        sr=SAMPLE_RATE
    )

    features = np.concatenate([
        np.mean(mfcc, axis=1),
        np.std(mfcc, axis=1),
        [np.mean(zcr), np.std(zcr)],
        [np.mean(rms), np.std(rms)],
        [np.mean(centroid), np.std(centroid)]
    ])

    return features.reshape(1, -1)


def predict_audio_emotion():
    print("\nRecording audio for 5 seconds...")
    print("Please speak naturally.")

    recording = sd.rec(
        int(DURATION * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    audio = recording.flatten()

    if np.max(np.abs(audio)) < 1e-5:
        raise RuntimeError("No usable audio detected. Check your microphone.")

    features = extract_audio_features(audio)

    probabilities = audio_model.predict_proba(features)[0]

    return probabilities


def main():
    print("\n====================================")
    print("       MINDPULSE AI ENGINE")
    print("====================================")

    try:
        facial_probabilities = predict_facial_emotion()

        audio_probabilities = predict_audio_emotion()

        result = fuse_emotions(
            facial_probabilities,
            audio_probabilities
        )

        print("\n========== ANALYSIS RESULT ==========")

        print(
            "Facial expression:",
            FACIAL_EMOTIONS[np.argmax(facial_probabilities)]
        )

        print(
            "Vocal signal:",
            AUDIO_EMOTIONS[np.argmax(audio_probabilities)]
        )

        print(
            "Combined signal category:",
            result["prediction"]
        )

        print(
            "Combined model score:",
            round(result["confidence"] * 100, 2),
            "%"
        )

        print("\n====================================")

    except KeyboardInterrupt:
        print("\nAnalysis cancelled.")

    except Exception as error:
        print("\nMindPulse AI Error:", error)


if __name__ == "__main__":
    main()
