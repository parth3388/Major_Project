import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import get_current_user
from app.enums import Modality
from app.ml.visual.model import VisualModelUnavailable
from app.ml.visual.preprocess import InvalidImageError
from app.ml.visual.provider import EstimatorHandle, get_estimator_handle
from app.models import AnalysisSession, User
from app.schemas import FaceBoxOut, VisualPredictionOut
from app.services import prediction as svc

router = APIRouter(prefix="/emotion", tags=["emotion"])

_ALLOWED_TYPES = {"image/jpeg", "image/png"}
DISCLAIMER = (
    "Estimate from facial cues only; not a medical diagnosis or a statement "
    "about what the person feels."
)


def _infer_and_store(
    db: Session,
    session: AnalysisSession,
    user: User,
    handle: EstimatorHandle,
    data: bytes,
) -> VisualPredictionOut:
    try:
        estimator = handle.get()
    except VisualModelUnavailable:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Visual model is not available"
        ) from None
    try:
        estimate = estimator.estimate_frame(data)
    except InvalidImageError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {"code": exc.code, "message": str(exc)},
        ) from None
    event = svc.store_visual_event(db, session, user, estimate)
    box = estimate.face_box
    return VisualPredictionOut(
        session_id=session.id,
        event_id=event.id,
        timestamp=estimate.timestamp,
        modality=Modality.VISUAL,
        label=estimate.label,
        confidence=estimate.confidence,
        uncertain=estimate.uncertain,
        reason=estimate.reason,
        face_detected=estimate.face_count > 0,
        face_count=estimate.face_count,
        face_box=FaceBoxOut(x=box[0], y=box[1], w=box[2], h=box[3]) if box else None,
        top_class=estimate.top_class,
        top_probability=estimate.top_probability,
        probabilities=estimate.probabilities,
        supported_probabilities=estimate.supported_probabilities,
        contempt_probability=estimate.contempt_probability,
        model=estimate.model or "",
        latency_ms=round(estimate.latency_ms, 2),
        disclaimer=DISCLAIMER,
    )


@router.post(
    "/predict",
    response_model=VisualPredictionOut,
    summary="Estimate emotion from one webcam frame",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Not the session owner, or consent not granted"},
        404: {"description": "Session not found"},
        409: {"description": "Session is not active"},
        413: {"description": "Frame too large"},
        415: {"description": "Content-Type must be image/jpeg or image/png"},
        422: {"description": "Invalid image or session_id"},
        503: {"description": "Model weights unavailable"},
    },
)
async def predict_visual(
    request: Request,
    session_id: uuid.UUID = Query(..., description="Active session to attach the event to"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    handle: EstimatorHandle = Depends(get_estimator_handle),
    settings: Settings = Depends(get_settings),
) -> VisualPredictionOut:
    """Body: one JPEG/PNG frame (raw bytes). The frame is decoded in memory and
    discarded; only the derived label/confidence/timestamp is stored."""
    # 1. Authorization first, before touching the body.
    session = await run_in_threadpool(svc.authorize_prediction, db, session_id, user)

    # 2. Cheap request validation.
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type not in _ALLOWED_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Content-Type must be image/jpeg or image/png",
        )
    limit = settings.visual_max_frame_bytes
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Frame too large")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Frame too large")
        chunks.append(chunk)
    data = b"".join(chunks)

    # 3. Inference + authorization re-check + persistence (blocking work).
    return await run_in_threadpool(_infer_and_store, db, session, user, handle, data)
