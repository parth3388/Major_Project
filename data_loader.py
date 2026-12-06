
import os
import cv2
import numpy as np

DATASET_PATH = "fer2013"

EMOTIONS = [
    "angry",
    "disgust",
    "fear",
    "happy",
    "neutral",
    "sad",
    "surprise"
]

IMAGE_SIZE = (48, 48)


def load_dataset(split):

    image_paths = []
    labels = []

    split_path = os.path.join(DATASET_PATH, split)

    # Collect image paths and their labels
    for label, emotion in enumerate(EMOTIONS):

        emotion_path = os.path.join(split_path, emotion)

        if not os.path.isdir(emotion_path):
            raise FileNotFoundError(
                f"Missing folder: {emotion_path}"
            )

        for filename in os.listdir(emotion_path):

            if filename.lower().endswith(
                (".jpg", ".jpeg", ".png")
            ):
                image_paths.append(
                    os.path.join(emotion_path, filename)
                )
                labels.append(label)

    total_images = len(image_paths)

    if total_images == 0:
        raise ValueError(f"No images found in {split_path}")

    print(f"\nLoading {split} dataset: {total_images} images")

    # Allocate memory once instead of creating thousands of arrays
    X = np.empty(
        (total_images, 48, 48, 1),
        dtype=np.uint8
    )

    y = np.array(labels, dtype=np.int64)

    valid_count = 0

    # Read and process images
    for index, image_path in enumerate(image_paths):

        image = cv2.imread(
            image_path,
            cv2.IMREAD_GRAYSCALE
        )

        if image is None:
            print(f"Skipping unreadable image: {image_path}")
            continue

        image = cv2.resize(image, IMAGE_SIZE)

        X[valid_count, :, :, 0] = image
        valid_count += 1

        if (index + 1) % 1000 == 0:
            print(f"Processed {index + 1}/{total_images} images")

    # Remove any unreadable images
    X = X[:valid_count]
    y = y[[cv2.imread(path, cv2.IMREAD_GRAYSCALE) is not None
           for path in image_paths]]

    # Normalize pixel values
    X = X.astype(np.float32) / 255.0

    print(f"Successfully loaded: {valid_count} images")

    return X, y


if __name__ == "__main__":

    X_train, y_train = load_dataset("train")
    X_test, y_test = load_dataset("test")

    print("\nDataset loaded successfully!")

    print("Training images:", X_train.shape)
    print("Training labels:", y_train.shape)

    print("Testing images:", X_test.shape)
    print("Testing labels:", y_test.shape)

    print("\nEmotion label mapping:")

    for index, emotion in enumerate(EMOTIONS):
        print(index, ":", emotion)
