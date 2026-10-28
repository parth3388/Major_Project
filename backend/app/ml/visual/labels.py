"""Explicit class mapping for the FER+ network (8 outputs) to MindPulse labels.

Probability semantics (see docs/visual-model.md):
  p8  = softmax(network scores)                 -> 8 classes, sums to 1
  contempt_probability = p8[contempt]            -> diagnostic only
  p7  = p8[7 supported] / (1 - p8[contempt])     -> renormalised, sums to 1
The decision uses p8 (so renormalisation can never inflate confidence).
Contempt has no MindPulse label and is never relabelled as another emotion.
"""

from app.enums import EmotionLabel

# Output order of emotion-ferplus-8 (verified against the model manifest).
MODEL_CLASSES: tuple[str, ...] = (
    "neutral",
    "happiness",
    "surprise",
    "sadness",
    "anger",
    "disgust",
    "fear",
    "contempt",
)

CONTEMPT_CLASS = "contempt"

# Network class name -> supported label. "contempt" is intentionally absent.
CLASS_TO_LABEL: dict[str, EmotionLabel] = {
    "neutral": EmotionLabel.NEUTRAL,
    "happiness": EmotionLabel.HAPPY,
    "surprise": EmotionLabel.SURPRISE,
    "sadness": EmotionLabel.SAD,
    "anger": EmotionLabel.ANGRY,
    "disgust": EmotionLabel.DISGUST,
    "fear": EmotionLabel.FEAR,
}

SUPPORTED_CLASSES: tuple[str, ...] = tuple(c for c in MODEL_CLASSES if c in CLASS_TO_LABEL)

assert set(CLASS_TO_LABEL) | {CONTEMPT_CLASS} == set(MODEL_CLASSES)
