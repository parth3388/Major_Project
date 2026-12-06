
import tensorflow as tf

from backend.ml.training.data_loader import load_dataset
from backend.ml.training.emotion_model import build_emotion_model
from backend.ml.paths import BEST_FACE_MODEL, FACE_MODEL

# Training configuration
EPOCHS = 10
BATCH_SIZE = 64

# Load training and testing datasets
print("Loading training dataset...")
X_train, y_train = load_dataset("train")

print("\nLoading testing dataset...")
X_test, y_test = load_dataset("test")

print("\nTraining data:", X_train.shape)
print("Testing data:", X_test.shape)

# Build CNN model
model = build_emotion_model()

# Display model architecture
model.summary()

# Save the best model during training
checkpoint = tf.keras.callbacks.ModelCheckpoint(
    str(BEST_FACE_MODEL),
    monitor="val_accuracy",
    save_best_only=True,
    mode="max",
    verbose=1
)

# Stop training if validation performance stops improving
early_stopping = tf.keras.callbacks.EarlyStopping(
    monitor="val_loss",
    patience=3,
    restore_best_weights=True
)

# Train the CNN
print("\nStarting MindPulse AI model training...")

history = model.fit(
    X_train,
    y_train,
    epochs=EPOCHS,
    batch_size=BATCH_SIZE,
    validation_split=0.1,
    callbacks=[checkpoint, early_stopping],
    shuffle=True
)

# Evaluate on separate test dataset
print("\nEvaluating model on test dataset...")

test_loss, test_accuracy = model.evaluate(
    X_test,
    y_test,
    batch_size=BATCH_SIZE
)

# Save final trained model
model.save(str(FACE_MODEL))

print("\nTraining completed!")
print(f"Test Accuracy: {test_accuracy * 100:.2f}%")
print(f"Test Loss: {test_loss:.4f}")
print("Model saved as emotion_model.keras")
