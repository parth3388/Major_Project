
import tensorflow as tf
from tensorflow.keras import layers, models


def build_emotion_model():

    model = models.Sequential([

        layers.Input(shape=(48, 48, 1)),

        # First convolution block
        layers.Conv2D(32, (3, 3), activation="relu"),
        layers.MaxPooling2D((2, 2)),

        # Second convolution block
        layers.Conv2D(64, (3, 3), activation="relu"),
        layers.MaxPooling2D((2, 2)),

        # Third convolution block
        layers.Conv2D(128, (3, 3), activation="relu"),
        layers.MaxPooling2D((2, 2)),

        # Convert feature maps into a vector
        layers.Flatten(),

        # Classification layers
        layers.Dense(128, activation="relu"),
        layers.Dropout(0.5),

        # Seven expression categories
        layers.Dense(7, activation="softmax")
    ])

    model.compile(
        optimizer="adam",
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"]
    )

    return model


if __name__ == "__main__":

    model = build_emotion_model()

    model.summary()

    model.save("emotion_model.keras")

    print("\nMindPulse AI CNN model created successfully!")
