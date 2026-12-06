from fastapi import APIRouter, Depends, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from backend.api.deps import csrf_protect, get_current_user
from backend.core.config import get_settings
from backend.core.rate_limit import predict_limiter
from backend.db.session import get_db
from backend.models import User
from backend.schemas.analysis import AnalysisOut
from backend.services import analysis_service, fusion_service, model_service
from backend.services.model_service import InvalidInputError

router = APIRouter(
    prefix="/predict",
    tags=["predict"],
    dependencies=[Depends(csrf_protect), Depends(predict_limiter)],
)


async def _read_limited(upload: UploadFile, max_mb: int, label: str) -> bytes:
    """Read an upload, rejecting empty or oversized files (never buffers more than the cap)."""
    limit = max_mb * 1024 * 1024
    data = await upload.read(limit + 1)
    if not data:
        raise InvalidInputError(f"The {label} file is empty.")
    if len(data) > limit:
        raise InvalidInputError(f"The {label} file is too large (max {max_mb} MB).")
    return data


@router.post("/face", response_model=AnalysisOut)
async def predict_face(file: UploadFile, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = await _read_limited(file, get_settings().max_image_mb, "image")
    result = await run_in_threadpool(model_service.predict_face, data)
    return analysis_service.save_analysis(db, user_id=user.id, kind="face", result=result)


@router.post("/audio", response_model=AnalysisOut)
async def predict_audio(file: UploadFile, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = await _read_limited(file, get_settings().max_audio_mb, "audio")
    result = await run_in_threadpool(model_service.predict_audio, data)
    return analysis_service.save_analysis(db, user_id=user.id, kind="voice", result=result)


@router.post("/multimodal", response_model=AnalysisOut)
async def predict_multimodal(
    face_file: UploadFile,
    audio_file: UploadFile,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    image = await _read_limited(face_file, s.max_image_mb, "image")
    audio = await _read_limited(audio_file, s.max_audio_mb, "audio")
    face = await run_in_threadpool(model_service.predict_face, image)
    voice = await run_in_threadpool(model_service.predict_audio, audio)
    fused = fusion_service.fuse_predictions(face, voice)
    return analysis_service.save_analysis(
        db,
        user_id=user.id,
        kind="multimodal",
        result=fused,
        details={"individual_predictions": fused["individual_predictions"]},
    )
