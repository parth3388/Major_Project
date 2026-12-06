"""Authentication business logic (no HTTP concerns)."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.core.errors import AppError, ConflictError, ForbiddenError, UnauthorizedError
from backend.core.security import (
    DUMMY_HASH,
    as_utc,
    hash_password,
    hash_token,
    new_one_time_token,
    utcnow,
    verify_password,
)
from backend.models import AuthToken, User
from backend.services import email_service


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def _issue_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    # Invalidate older unused tokens of the same purpose.
    now = utcnow()
    for old in db.scalars(
        select(AuthToken).where(
            AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None)
        )
    ):
        old.used_at = now
    raw, hashed = new_one_time_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hashed, expires_at=now + lifetime))
    db.commit()
    return raw


def _consume_token(db: Session, raw: str, purpose: str) -> User:
    token = db.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose)
    )
    if not token or token.used_at is not None or as_utc(token.expires_at) < utcnow():
        raise AppError("This link is invalid or has expired.", code="invalid_token")
    token.used_at = utcnow()
    user = db.get(User, token.user_id)
    if not user or not user.is_active:
        raise AppError("This link is invalid or has expired.", code="invalid_token")
    return user


def register(db: Session, *, full_name: str, email: str, password: str) -> User:
    email = normalize_email(email)
    if get_user_by_email(db, email):
        raise ConflictError("An account with this email already exists.", code="email_taken")
    user = User(email=email, full_name=full_name, password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # lost a race with a concurrent signup
        db.rollback()
        raise ConflictError("An account with this email already exists.", code="email_taken")
    send_verification_email(db, user)
    return user


def ensure_verified(user: User) -> None:
    if get_settings().require_email_verification and not user.email_verified:
        raise ForbiddenError(
            "Please verify your email first. Check your inbox for the verification link.",
            code="email_not_verified",
        )


def authenticate(db: Session, *, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    # Always run bcrypt so response time doesn't reveal whether the email exists.
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid or not user.is_active:
        raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
    ensure_verified(user)  # only reached with the correct password
    user.last_login_at = utcnow()
    db.commit()
    return user


def request_password_reset(db: Session, email: str) -> None:
    user = get_user_by_email(db, email)
    if not user or not user.is_active:
        return  # same response either way: don't reveal which emails exist
    s = get_settings()
    raw = _issue_token(db, user, "reset", timedelta(minutes=s.reset_token_minutes))
    email_service.send_password_reset(user.email, user.full_name, raw)


def reset_password(db: Session, *, token: str, password: str) -> None:
    user = _consume_token(db, token, "reset")
    user.password_hash = hash_password(password)
    user.token_version += 1  # signs out every existing session
    db.commit()


def send_verification_email(db: Session, user: User) -> None:
    if user.email_verified:
        return
    raw = _issue_token(db, user, "verify", timedelta(hours=get_settings().verify_token_hours))
    email_service.send_verification(user.email, user.full_name, raw)


def verify_email(db: Session, token: str) -> User:
    user = _consume_token(db, token, "verify")
    user.email_verified_at = user.email_verified_at or utcnow()
    db.commit()
    return user


def update_profile(db: Session, user: User, *, full_name: str) -> User:
    user.full_name = full_name
    db.commit()
    return user


def change_password(db: Session, user: User, *, current_password: str, new_password: str) -> User:
    if not verify_password(current_password, user.password_hash):
        raise AppError("Your current password is incorrect.", code="wrong_password")
    user.password_hash = hash_password(new_password)
    user.token_version += 1  # signs out other devices; caller re-issues this session's cookie
    db.commit()
    return user


def resend_verification(db: Session, email: str) -> None:
    user = get_user_by_email(db, email)
    if user and user.is_active and not user.email_verified:  # silent otherwise: no account enumeration
        send_verification_email(db, user)
