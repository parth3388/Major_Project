"""Audit trail writer. Records ids and action names only (no secrets/media)."""

import uuid

from sqlalchemy.orm import Session

from app.enums import AuditAction
from app.models import AuditLog


def record(
    db: Session,
    action: AuditAction,
    user_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
) -> None:
    """Stage an audit row; the caller commits it with the surrounding change."""
    db.add(AuditLog(action=action, user_id=user_id, session_id=session_id))
