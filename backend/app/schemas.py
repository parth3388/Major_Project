"""Pydantic request/response schemas. Never include password hashes."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.enums import (
    ConsentStatus,
    EmotionLabel,
    Modality,
    Role,
    SessionStatus,
)


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth -----------------------------------------------------------------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("display_name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("display_name must not be blank")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(_Out):
    id: uuid.UUID
    email: EmailStr
    display_name: str
    role: Role
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# --- sessions -------------------------------------------------------------
class SessionCreate(BaseModel):
    retention_days: int | None = Field(
        default=None,
        ge=1,
        description="Days to keep derived events; capped by server maximum.",
    )


class ConsentUpdate(BaseModel):
    status: ConsentStatus

    @field_validator("status")
    @classmethod
    def _not_pending(cls, v: ConsentStatus) -> ConsentStatus:
        if v == ConsentStatus.PENDING:
            raise ValueError("status must be 'granted' or 'withdrawn'")
        return v


class SessionOut(_Out):
    id: uuid.UUID
    user_id: uuid.UUID
    status: SessionStatus
    consent_status: ConsentStatus
    consent_updated_at: datetime | None
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    retention_until: datetime


class SessionList(BaseModel):
    items: list[SessionOut]
    total: int
    limit: int
    offset: int


class EmotionEventOut(_Out):
    id: uuid.UUID
    timestamp: datetime
    modality: Modality
    label: EmotionLabel
    confidence: float | None


class HistoryOut(BaseModel):
    session_id: uuid.UUID
    items: list[EmotionEventOut]
    total: int
    limit: int
    offset: int


class DeletionOut(BaseModel):
    session_id: uuid.UUID
    status: SessionStatus
    events_deleted: int
    deleted_at: datetime
