
import cv2

# Load face detection model
face_cascade = cv2.CascadeClassifier(
    "haarcascade_frontalface_default.xml"
)

# Open webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Error: Cannot access webcam")
    exit()

print("MindPulse AI - Face ROI Extraction Started")

while True:
    success, frame = camera.read()

    if not success:
        break

    # Convert frame to grayscale for face detection
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Detect faces
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30)
    )

    for (x, y, w, h) in faces:

        # Extract face from original color frame
        face_roi = frame[y:y+h, x:x+w]

        # Resize face for model input
        face_resized = cv2.resize(
            face_roi,
            (224, 224)
        )

        # Draw rectangle on original frame
        cv2.rectangle(
            frame,
            (x, y),
            (x+w, y+h),
            (0, 255, 0),
            2
        )

        # Display extracted face
        cv2.imshow("MindPulse AI - Extracted Face", face_resized)

    # Display original webcam
    cv2.imshow("MindPulse AI - Webcam", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()
