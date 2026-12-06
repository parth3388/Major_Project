from fastapi import Depends, Request
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.core.errors import ForbiddenError, UnauthorizedError
from backend.core.security import decode_session_token
from backend.db.session import get_db
from backend.models import User
from backend.services import auth_service

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "MindPulse"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def csrf_protect(request: Request) -> None:
    """Cookie auth + a custom header the browser won't add cross-site without CORS approval."""
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise ForbiddenError("Missing CSRF header.", code="csrf_failed")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(get_settings().cookie_name)
    payload = decode_session_token(token) if token else None
    if not payload:
        raise UnauthorizedError("Please sign in to continue.", code="not_authenticated")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active or user.token_version != payload.get("ver"):
        raise UnauthorizedError("Your session has expired. Please sign in again.", code="session_expired")
    auth_service.ensure_verified(user)
    return user
