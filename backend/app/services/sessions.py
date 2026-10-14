"""Session lifecycle, consent and deletion rules.

Lifecycle:  created --start (consent granted)--> active --stop--> stopped
Consent withdrawal ends the session. Stopped sessions never restart.
Deletion removes all derived events and leaves a metadata tombstone
(status=deleted) so the audit trail keeps a valid session reference.
"""

import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.enums import AuditAction, ConsentStatus, Role, SessionStatus
from app.models import AnalysisSession, EmotionEvent, User
from app.services import audit
from app.timeutil import utcnow


def _deny(db: Session, user: User, session_id: uuid.UUID) -> HTTPException:
    audit.record(db, AuditAction.ACCESS_DENIED, user.id, session_id)
    db.commit()  # persist the denial even though the request fails
    return HTTPException(status.HTTP_403_FORBIDDEN, "No access to this session")


def load_session(
    db: Session, session_id: uuid.UUID, user: User, *, owner_only: bool = False
) -> AnalysisSession:
    """Fetch a session the user may access, or raise 404/403.

    Owners always pass. Admins may read (never mutate) other users' sessions;
    such reads are audited. Deleted sessions look like they do not exist.
    """
    session = db.get(AnalysisSession, session_id)
    if session is None or session.status == SessionStatus.DELETED:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    if session.user_id != user.id:
        if owner_only or user.role != Role.ADMIN:
            raise _deny(db, user, session.id)
        audit.record(db, AuditAction.SESSION_READ, user.id, session.id)
    return session


def create_session(
    db: Session, user: User, settings: Settings, retention_days: int | None
) -> AnalysisSession:
    days = min(
        retention_days or settings.default_retention_days, settings.max_retention_days
    )
    session = AnalysisSession(retention_until=utcnow() + timedelta(days=days), user_id=user.id)
    db.add(session)
    db.flush()
    audit.record(db, AuditAction.SESSION_CREATE, user.id, session.id)
    db.commit()
    return session


def _end(session: AnalysisSession, now: datetime) -> None:
    session.status = SessionStatus.STOPPED
    session.ended_at = now


def update_consent(
    db: Session, session: AnalysisSession, user: User, new_status: ConsentStatus
) -> AnalysisSession:
    now = utcnow()
    if session.consent_status == new_status:
        return session  # idempotent

    if new_status == ConsentStatus.GRANTED:
        if (
            session.consent_status == ConsentStatus.WITHDRAWN
            or session.status != SessionStatus.CREATED
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Consent cannot be granted for this session; create a new session",
            )
        session.consent_status = ConsentStatus.GRANTED
        session.consent_updated_at = now
        audit.record(db, AuditAction.CONSENT_GRANTED, user.id, session.id)
    else:  # withdrawn
        was_live = session.status in (SessionStatus.CREATED, SessionStatus.ACTIVE)
        was_active = session.status == SessionStatus.ACTIVE
        session.consent_status = ConsentStatus.WITHDRAWN
        session.consent_updated_at = now
        audit.record(db, AuditAction.CONSENT_WITHDRAWN, user.id, session.id)
        if was_live:
            _end(session, now)
        if was_active:
            audit.record(db, AuditAction.SESSION_STOP, user.id, session.id)
    db.commit()
    return session


def start_session(db: Session, session: AnalysisSession, user: User) -> AnalysisSession:
    if session.consent_status != ConsentStatus.GRANTED:
        audit.record(db, AuditAction.SESSION_START_DENIED, user.id, session.id)
        db.commit()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Consent must be granted before a session can start",
        )
    if session.status != SessionStatus.CREATED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Session is {session.status.value} and cannot be started",
        )
    session.status = SessionStatus.ACTIVE
    session.started_at = utcnow()
    audit.record(db, AuditAction.SESSION_START, user.id, session.id)
    db.commit()
    return session


def stop_session(db: Session, session: AnalysisSession, user: User) -> AnalysisSession:
    if session.status == SessionStatus.STOPPED:
        return session  # idempotent
    _end(session, utcnow())
    audit.record(db, AuditAction.SESSION_STOP, user.id, session.id)
    db.commit()
    return session


def _erase(db: Session, session: AnalysisSession, now: datetime) -> int:
    count = db.execute(
        delete(EmotionEvent).where(EmotionEvent.session_id == session.id)
    ).rowcount
    if session.status in (SessionStatus.CREATED, SessionStatus.ACTIVE):
        _end(session, now)
    session.status = SessionStatus.DELETED
    session.deleted_at = now
    return count


def delete_session(db: Session, session: AnalysisSession, user: User) -> tuple[int, datetime]:
    now = utcnow()
    count = _erase(db, session, now)
    audit.record(db, AuditAction.SESSION_DELETE, user.id, session.id)
    db.commit()
    return count, now


def purge_expired(db: Session, now: datetime | None = None) -> int:
    """Delete derived events of sessions past retention_until. Returns count.

    Not scheduled automatically; run via `python -m app.cli purge-expired`.
    """
    now = now or utcnow()
    expired = db.scalars(
        select(AnalysisSession).where(
            AnalysisSession.retention_until <= now,
            AnalysisSession.status != SessionStatus.DELETED,
        )
    ).all()
    for session in expired:
        _erase(db, session, now)
        audit.record(db, AuditAction.SESSION_EXPIRED, None, session.id)
    db.commit()
    return len(expired)


def list_sessions(
    db: Session, user: User, limit: int, offset: int, status_filter: SessionStatus | None
) -> tuple[list[AnalysisSession], int]:
    conditions = [
        AnalysisSession.user_id == user.id,
        AnalysisSession.status != SessionStatus.DELETED,
    ]
    if status_filter is not None:
        conditions.append(AnalysisSession.status == status_filter)
    total = db.scalar(select(func.count()).select_from(AnalysisSession).where(*conditions))
    items = db.scalars(
        select(AnalysisSession)
        .where(*conditions)
        .order_by(AnalysisSession.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(items), total or 0


def session_history(
    db: Session,
    session: AnalysisSession,
    user: User,
    start: datetime | None,
    end: datetime | None,
    limit: int,
    offset: int,
) -> tuple[list[EmotionEvent], int]:
    conditions = [EmotionEvent.session_id == session.id]
    if start is not None:
        conditions.append(EmotionEvent.timestamp >= start)
    if end is not None:
        conditions.append(EmotionEvent.timestamp <= end)
    total = db.scalar(select(func.count()).select_from(EmotionEvent).where(*conditions))
    items = db.scalars(
        select(EmotionEvent)
        .where(*conditions)
        .order_by(EmotionEvent.timestamp.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    audit.record(db, AuditAction.HISTORY_VIEW, user.id, session.id)
    db.commit()
    return list(items), total or 0
