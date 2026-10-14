from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import get_current_user
from app.enums import AuditAction, Role
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenOut, UserOut
from app.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    verify_password,
)
from app.services import audit

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> User:
    """Create an account. New accounts always get the `user` role."""
    email = body.email.lower()
    conflict = HTTPException(status.HTTP_409_CONFLICT, "Email is already registered")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise conflict
    user = User(
        email=email,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
        role=Role.USER,
    )
    db.add(user)
    try:
        db.flush()
        audit.record(db, AuditAction.USER_REGISTER, user.id)
        db.commit()
    except IntegrityError:  # concurrent duplicate registration
        db.rollback()
        raise conflict from None
    return user


@router.post("/login", response_model=TokenOut)
def login(
    body: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None:
        burn_password_check(body.password)
    if user is None or not verify_password(user.password_hash, body.password):
        audit.record(db, AuditAction.USER_LOGIN_FAILED, user.id if user else None)
        db.commit()
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_in = create_access_token(user.id, settings)
    audit.record(db, AuditAction.USER_LOGIN, user.id)
    db.commit()
    return TokenOut(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
