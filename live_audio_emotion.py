
import sounddevice as sd
import numpy as np
import librosa
import joblib

# Load trained audio emotion model
model = joblib.load("audio_emotion_model.pkl")

SAMPLE_RATE = 22050
DURATION = 5

EMOTIONS = [
    "Neutral",
    "Calm",
    "Happy",
    "Sad",
    "Angry",
    "Fearful",
    "Disgust",
    "Surprised"
]

def extract_features(audio):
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

print("MindPulse AI - Live Audio Emotion Detection")
print("--------------------------------------------")

while True:
    input("\nPress ENTER to record 5 seconds (or Ctrl+C to stop)...")

    print("Recording... Speak naturally.")

    recording = sd.rec(
        int(DURATION * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    audio = recording.flatten()

    features = extract_features(audio)

    prediction = model.predict(features)[0]
    probabilities = model.predict_proba(features)[0]

    emotion = EMOTIONS[prediction]
    confidence = probabilities[prediction] * 100

    print("\nAudio signal prediction:", emotion)
    print("Model confidence:", round(confidence, 2), "%")
    print("--------------------------------------------")
