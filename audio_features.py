
import librosa
import numpy as np
import os

# Audio file path
AUDIO_PATH = "audio_sample.wav"

# Check whether recording exists
if not os.path.exists(AUDIO_PATH):
    raise FileNotFoundError(
        "Audio file not found. Run audio_capture.py first."
    )

# Load audio
audio, sample_rate = librosa.load(
    AUDIO_PATH,
    sr=22050,
    mono=True
)

print("Audio loaded successfully")
print("Sample rate:", sample_rate)
print("Audio duration:", len(audio) / sample_rate, "seconds")

# 1. Extract MFCC features
mfcc = librosa.feature.mfcc(
    y=audio,
    sr=sample_rate,
    n_mfcc=13
)

# 2. Extract Zero Crossing Rate
zcr = librosa.feature.zero_crossing_rate(
    y=audio
)

# 3. Extract RMS Energy
rms = librosa.feature.rms(
    y=audio
)

# 4. Extract Spectral Centroid
centroid = librosa.feature.spectral_centroid(
    y=audio,
    sr=sample_rate
)

# Calculate mean and standard deviation
# for each feature across time
features = np.concatenate([
    np.mean(mfcc, axis=1),
    np.std(mfcc, axis=1),
    [np.mean(zcr), np.std(zcr)],
    [np.mean(rms), np.std(rms)],
    [np.mean(centroid), np.std(centroid)]
])

# Save extracted features
np.save("audio_features.npy", features)

print("\nAudio feature extraction completed!")
print("MFCC shape:", mfcc.shape)
print("ZCR shape:", zcr.shape)
print("RMS shape:", rms.shape)
print("Centroid shape:", centroid.shape)
print("Final feature vector shape:", features.shape)
print("Features saved as audio_features.npy")
