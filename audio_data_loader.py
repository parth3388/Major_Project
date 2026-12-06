
import os
import librosa
import numpy as np

DATASET_PATH = "audio_dataset"
SAMPLE_RATE = 22050
EMOTION_MAP = {
    "01": "neutral",
    "02": "calm",
    "03": "happy",
    "04": "sad",
    "05": "angry",
    "06": "fearful",
    "07": "disgust",
    "08": "surprised"
}

def extract_features(file_path):
    audio, sr = librosa.load(
        file_path,
        sr=SAMPLE_RATE,
        mono=True
    )

    mfcc = librosa.feature.mfcc(y=audio, sr=sr, n_mfcc=13)
    zcr = librosa.feature.zero_crossing_rate(y=audio)
    rms = librosa.feature.rms(y=audio)
    centroid = librosa.feature.spectral_centroid(y=audio, sr=sr)

    features = np.concatenate([
        np.mean(mfcc, axis=1),
        np.std(mfcc, axis=1),
        [np.mean(zcr), np.std(zcr)],
        [np.mean(rms), np.std(rms)],
        [np.mean(centroid), np.std(centroid)]
    ])

    return features

def load_dataset():
    X = []
    y = []

    for actor_folder in sorted(os.listdir(DATASET_PATH)):
        actor_path = os.path.join(DATASET_PATH, actor_folder)

        if not os.path.isdir(actor_path):
            continue

        for filename in os.listdir(actor_path):
            if not filename.lower().endswith(".wav"):
                continue

            parts = filename.split("-")

            if len(parts) < 7:
                continue

            emotion_code = parts[2]
            if emotion_code not in EMOTION_MAP:
                continue

            file_path = os.path.join(actor_path, filename)

            try:
                features = extract_features(file_path)
                X.append(features)
                y.append(int(emotion_code) - 1)
            except Exception as error:
                print(f"Skipping {filename}: {error}")

        print(f"Processed {actor_folder}")

    X = np.array(X, dtype=np.float32)
    y = np.array(y, dtype=np.int64)

    np.save("audio_X.npy", X)
    np.save("audio_y.npy", y)

    print("\nAudio dataset loading completed!")
    print("Features shape:", X.shape)
    print("Labels shape:", y.shape)

    return X, y

if __name__ == "__main__":
    load_dataset()
