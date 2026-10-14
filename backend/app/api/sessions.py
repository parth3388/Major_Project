import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import get_current_user
from app.enums import SessionStatus
from app.models import AnalysisSession, User
from app.schemas import (
    ConsentUpdate,
    DeletionOut,
    HistoryOut,
    SessionCreate,
    SessionList,
    SessionOut,
)
from app.services import sessions as svc

router = APIRouter(prefix="/session", tags=["sessions"])

_AWARE = "ISO-8601 timestamp with timezone, e.g. 2026-10-14T10:00:00Z"


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    body: SessionCreate | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisSession:
    """Create a session in `created` state with consent `pending`."""
    days = body.retention_days if body else None
    return svc.create_session(db, user, settings, days)


@router.get("", response_model=SessionList)
def list_sessions(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_filter: SessionStatus | None = Query(None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionList:
    """List the caller's own (non-deleted) sessions, newest first."""
    if status_filter == SessionStatus.DELETED:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid status filter")
    items, total = svc.list_sessions(db, user, limit, offset, status_filter)
    return SessionList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{session_id}", response_model=SessionOut)
def get_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisSession:
    session = svc.load_session(db, session_id, user)
    db.commit()  # persists the audit row for admin (non-owner) reads
    return session


@router.put("/{session_id}/consent", response_model=SessionOut)
def update_consent(
    session_id: uuid.UUID,
    body: ConsentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisSession:
    """Grant or withdraw consent. Withdrawal also ends the session."""
    session = svc.load_session(db, session_id, user, owner_only=True)
    return svc.update_consent(db, session, user, body.status)


@router.post("/{session_id}/start", response_model=SessionOut)
def start_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisSession:
    """Start a session. 403 unless consent has been granted."""
    session = svc.load_session(db, session_id, user, owner_only=True)
    return svc.start_session(db, session, user)


@router.post("/{session_id}/stop", response_model=SessionOut)
def stop_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisSession:
    session = svc.load_session(db, session_id, user, owner_only=True)
    return svc.stop_session(db, session, user)


@router.get("/{session_id}/history", response_model=HistoryOut)
def session_history(
    session_id: uuid.UUID,
    start: datetime | None = Query(None, alias="from", description=_AWARE),
    end: datetime | None = Query(None, alias="to", description=_AWARE),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HistoryOut:
    """Stored derived emotion events, oldest first, optional time range."""
    for value in (start, end):
        if value is not None and value.tzinfo is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Timestamps must include a timezone",
            )
    if start and end and start > end:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "'from' must not be after 'to'"
        )
    session = svc.load_session(db, session_id, user)
    items, total = svc.session_history(db, session, user, start, end, limit, offset)
    return HistoryOut(
        session_id=session.id, items=items, total=total, limit=limit, offset=offset
    )


@router.delete("/{session_id}", response_model=DeletionOut)
def delete_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeletionOut:
    """Erase all stored derived events for the session (owner only)."""
    session = svc.load_session(db, session_id, user, owner_only=True)
    count, when = svc.delete_session(db, session, user)
    return DeletionOut(
        session_id=session.id,
        status=session.status,
        events_deleted=count,
        deleted_at=when,
    )
