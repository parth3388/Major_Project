"""Password hashing, JWT sessions and one-time tokens."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from backend.core.config import get_settings

MAX_PASSWORD_BYTES = 72  # bcrypt limit


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:MAX_PASSWORD_BYTES], password_hash.encode())
    except ValueError:
        return False


# A valid hash used to equalise timing when the email is unknown.
DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


def create_session_token(user_id: int, token_version: int, remember: bool) -> tuple[str, int]:
    """Returns (jwt, max_age_seconds)."""
    s = get_settings()
    lifetime = timedelta(days=s.remember_me_days) if remember else timedelta(hours=s.session_hours)
    now = utcnow()
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm), int(lifetime.total_seconds())


def decode_session_token(token: str) -> dict | None:
    s = get_settings()
    try:
        return jwt.decode(token, s.secret_key, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        return None


def new_one_time_token() -> tuple[str, str]:
    """Returns (raw_token_for_email, sha256_hash_for_db)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
