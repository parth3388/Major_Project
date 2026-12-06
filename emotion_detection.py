
import cv2
import numpy as np
import tensorflow as tf

# Load trained emotion recognition model
model = tf.keras.models.load_model("emotion_model.keras")

# Load face detection model
face_cascade = cv2.CascadeClassifier(
    "haarcascade_frontalface_default.xml"
)

if face_cascade.empty():
    raise RuntimeError("Face detection model could not be loaded")

# Emotion categories
EMOTIONS = [
    "Angry",
    "Disgust",
    "Fear",
    "Happy",
    "Neutral",
    "Sad",
    "Surprise"
]

# Start webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    raise RuntimeError("Cannot access webcam")

print("MindPulse AI - Emotion Recognition Started")
print("Press Q to exit")

while True:

    success, frame = camera.read()

    if not success:
        print("Unable to read webcam frame")
        break

    # Convert image to grayscale
    gray = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY
    )

    # Detect faces
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )

    for (x, y, w, h) in faces:

        # Extract face region
        face = gray[y:y+h, x:x+w]

        # Resize image to model input size
        face = cv2.resize(face, (48, 48))

        # Normalize pixel values
        face = face.astype("float32") / 255.0

        # Prepare CNN input
        face = np.expand_dims(face, axis=(0, -1))

        # Predict emotion probabilities
        predictions = model.predict(
            face,
            verbose=0
        )[0]

        emotion_index = np.argmax(predictions)
        emotion = EMOTIONS[emotion_index]
        confidence = predictions[emotion_index] * 100

        # Draw face rectangle
        cv2.rectangle(
            frame,
            (x, y),
            (x+w, y+h),
            (0, 255, 0),
            2
        )

        # Display prediction
        label = f"{emotion}: {confidence:.1f}%"

        cv2.putText(
            frame,
            label,
            (x, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )

    # Display webcam window
    cv2.imshow(
        "MindPulse AI - Emotion Recognition",
        frame
    )

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()
