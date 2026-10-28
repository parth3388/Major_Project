"""Domain enumerations shared by models, schemas and services."""

from enum import Enum


class Role(str, Enum):
    USER = "user"
    ADMIN = "admin"


class ConsentStatus(str, Enum):
    PENDING = "pending"
    GRANTED = "granted"
    WITHDRAWN = "withdrawn"


class SessionStatus(str, Enum):
    CREATED = "created"
    ACTIVE = "active"
    STOPPED = "stopped"
    DELETED = "deleted"  # tombstone: derived events removed, metadata kept


class Modality(str, Enum):
    VISUAL = "visual"
    AUDIO = "audio"
    FUSED = "fused"


class EmotionLabel(str, Enum):
    """Provisional label set (FER-2013 classes + explicit uncertainty).

    The final cross-modal mapping is defined in Phase 5. Labels are stored as
    plain strings, so extending this enum needs no schema migration.
    """

    ANGRY = "angry"
    DISGUST = "disgust"
    FEAR = "fear"
    HAPPY = "happy"
    NEUTRAL = "neutral"
    SAD = "sad"
    SURPRISE = "surprise"
    UNCERTAIN = "uncertain"


class AuditAction(str, Enum):
    USER_REGISTER = "user.register"
    USER_LOGIN = "user.login"
    USER_LOGIN_FAILED = "user.login_failed"
    SESSION_CREATE = "session.create"
    CONSENT_GRANTED = "consent.granted"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    SESSION_START = "session.start"
    SESSION_START_DENIED = "session.start_denied"
    SESSION_STOP = "session.stop"
    SESSION_READ = "session.read"  # non-owner (admin) read
    HISTORY_VIEW = "session.history_view"
    SESSION_DELETE = "session.delete"
    SESSION_EXPIRED = "session.expired_delete"
    ACCESS_DENIED = "access.denied"
    PREDICTION_DENIED = "prediction.denied"  # inference refused: consent missing
