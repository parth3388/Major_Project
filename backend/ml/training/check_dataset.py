
import os
from backend.ml.paths import FER_DATASET

dataset_path = str(FER_DATASET)

classes = [
    "angry",
    "disgust",
    "fear",
    "happy",
    "neutral",
    "sad",
    "surprise"
]

for split in ["train", "test"]:
    print(f"\n{split.upper()} DATASET")

    for emotion in classes:
        folder_path = os.path.join(
            dataset_path,
            split,
            emotion
        )

        if not os.path.exists(folder_path):
            print(f"{emotion}: Folder missing")
            continue

        images = [
            file for file in os.listdir(folder_path)
            if file.lower().endswith((".jpg", ".jpeg", ".png"))
        ]

        print(f"{emotion}: {len(images)} images")
