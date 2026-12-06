"""Single source of truth for ML file locations."""
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
MODELS_DIR = ML_DIR / "models"
DATA_DIR = ML_DIR / "data"

FACE_MODEL = MODELS_DIR / "emotion_model.keras"
BEST_FACE_MODEL = MODELS_DIR / "best_emotion_model.keras"
AUDIO_MODEL = MODELS_DIR / "audio_emotion_model.pkl"
HAAR_CASCADE = MODELS_DIR / "haarcascade_frontalface_default.xml"

FER_DATASET = DATA_DIR / "fer2013"
AUDIO_DATASET = DATA_DIR / "audio_dataset"
AUDIO_X = DATA_DIR / "audio_X.npy"
AUDIO_Y = DATA_DIR / "audio_y.npy"
AUDIO_FEATURES = DATA_DIR / "audio_features.npy"
AUDIO_SAMPLE = DATA_DIR / "audio_sample.wav"
