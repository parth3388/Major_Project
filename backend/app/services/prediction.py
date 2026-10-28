"""Authorization gate and persistence for visual predictions.

Every prediction re-validates, server side and against the database:
  ownership -> consent granted -> session active.
Only derived fields are persisted (existing EmotionEvent columns); the
probability vector and the frame never reach the database or the logs.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.enums import (
    AuditAction,
    ConsentStatus,
    Modality,
    SessionStatus,
)
from app.ml.visual.estimator import VisualEstimate
from app.models import AnalysisSession, EmotionEvent, User
from app.services import audit
from app.services.sessions import load_session


def _require_predictable(db: Session, user: User, session: AnalysisSession) -> None:
    if session.consent_status != ConsentStatus.GRANTED:
        audit.record(db, AuditAction.PREDICTION_DENIED, user.id, session.id)
        db.commit()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Consent has not been granted for this session"
        )
    if session.status != SessionStatus.ACTIVE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Session is {session.status.value}; predictions require an active session",
        )


def authorize_prediction(
    db: Session, session_id: uuid.UUID, user: User
) -> AnalysisSession:
    """Owner-only; 404 missing/deleted, 403 not owner or no consent, 409 not active."""
    session = load_session(db, session_id, user, owner_only=True)
    _require_predictable(db, user, session)
    return session


def store_visual_event(
    db: Session, session: AnalysisSession, user: User, estimate: VisualEstimate
) -> EmotionEvent:
    """Re-check authorization against fresh DB state, then persist derived fields.

    Called after inference, so consent withdrawn or a session stopped while the
    frame was being processed prevents storage.
    """
    db.refresh(session)
    _require_predictable(db, user, session)
    event = EmotionEvent(
        session_id=session.id,
        timestamp=estimate.timestamp,
        modality=Modality.VISUAL,
        label=estimate.label,
        confidence=estimate.confidence,  # None for uncertain results
    )
    db.add(event)
    db.commit()
    return event
