
import cv2
import numpy as np

# Load face detection model
face_cascade = cv2.CascadeClassifier(
    "haarcascade_frontalface_default.xml"
)

# Open webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Error: Cannot access webcam")
    exit()

print("MindPulse AI - Emotion Preprocessing Started")

while True:
    success, frame = camera.read()

    if not success:
        break

    # Convert frame to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Detect faces
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )

    for (x, y, w, h) in faces:

        # Extract face region
        face_roi = gray[y:y+h, x:x+w]

        # Resize to 48x48
        face_resized = cv2.resize(
            face_roi,
            (48, 48)
        )

        # Normalize pixel values between 0 and 1
        face_normalized = face_resized.astype("float32") / 255.0

        # Prepare input shape for CNN model
        model_input = np.expand_dims(
            face_normalized,
            axis=(0, -1)
        )

        print("Model input shape:", model_input.shape)

        # Display processed face
        cv2.imshow(
            "MindPulse AI - Processed Face",
            face_resized
        )

        # Draw rectangle
        cv2.rectangle(
            frame,
            (x, y),
            (x+w, y+h),
            (0, 255, 0),
            2
        )

    cv2.imshow("MindPulse AI - Webcam", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()
