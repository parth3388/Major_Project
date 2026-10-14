"""Password hashing and access-token helpers (no web framework imports)."""

import uuid
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import Settings
from app.timeutil import utcnow

_ALGORITHM = "HS256"
_hasher = PasswordHasher()  # Argon2id with library defaults
_dummy_hash: str | None = None


class TokenError(Exception):
    """Token missing claims, expired, tampered with, or otherwise invalid."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def burn_password_check(password: str) -> None:
    """Spend comparable time when the account does not exist (timing parity)."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash("mindpulse-timing-parity")
    verify_password(_dummy_hash, password)


def create_access_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, int]:
    now = utcnow()
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "iat": now, "exp": now + lifetime}
    token = jwt.encode(payload, settings.secret_key, algorithm=_ALGORITHM)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str, settings: Settings) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        return uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise TokenError("invalid token") from exc
