
import cv2

# Access laptop webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Error: Webcam not accessible")
    exit()

print("MindPulse AI Camera Started")
print("Press Q to close the camera")

while True:
    success, frame = camera.read()

    if not success:
        print("Error: Unable to read webcam")
        break

    # Display webcam video
    cv2.imshow("MindPulse AI - Live Camera", frame)

    # Press Q to exit
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()
