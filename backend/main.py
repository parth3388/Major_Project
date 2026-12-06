
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from backend.services.fusion_service import fuse_predictions
from backend.services.model_service import predict_face, predict_audio

app = FastAPI(
    title="MindPulse AI API",
    description="Facial Expression and Vocal Signal Analysis API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def health_check():
    return {
        "status": "running",
        "message": "MindPulse AI API is working"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/predict/face")
async def predict_face_endpoint(file: UploadFile = File(...)):
    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image file")

    try:
        return predict_face(image_bytes)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/predict/audio")
async def predict_audio_endpoint(file: UploadFile = File(...)):
    audio_bytes = await file.read()

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    try:
        return predict_audio(audio_bytes)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

@app.post("/predict/multimodal")
async def predict_multimodal_endpoint(
    face_file: UploadFile = File(...),
    audio_file: UploadFile = File(...)
    ):
    image_bytes = await face_file.read()
    audio_bytes = await audio_file.read()

    if not image_bytes or not audio_bytes:
        raise HTTPException(
            status_code=400,
            detail="Both image and audio files are required"
        )

    try:
        face_result = predict_face(image_bytes)
        audio_result = predict_audio(audio_bytes)

        return fuse_predictions(face_result, audio_result)

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))