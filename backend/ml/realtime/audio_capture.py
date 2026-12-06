
import sounddevice as sd
from scipy.io.wavfile import write
import numpy as np
from backend.ml.paths import AUDIO_SAMPLE

# Audio configuration
SAMPLE_RATE = 22050
DURATION = 5
CHANNELS = 1

print("MindPulse AI - Audio Recording")
print("Recording will start now...")
print("Please speak naturally for 5 seconds.")

# Record audio from microphone
recording = sd.rec(
    int(DURATION * SAMPLE_RATE),
    samplerate=SAMPLE_RATE,
    channels=CHANNELS,
    dtype="float32"
)

# Wait until recording finishes
sd.wait()

# Convert audio to 16-bit PCM format
audio_data = np.int16(
    recording * 32767
)

# Save recording
write(
    str(AUDIO_SAMPLE),
    SAMPLE_RATE,
    audio_data
)

print("Recording completed!")
print("Audio saved as audio_sample.wav")
