from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.api.deps import csrf_protect, get_current_user
from backend.core.config import get_settings
from backend.core.rate_limit import auth_limiter
from backend.core.security import create_session_token
from backend.db.session import get_db
from backend.models import User
from backend.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MessageOut,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SignInRequest,
    SignUpOut,
    SignUpRequest,
    UpdateProfileRequest,
    UserOut,
    VerifyEmailRequest,
)
from backend.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(csrf_protect)])
limited = [Depends(auth_limiter)]


def _set_session_cookie(response: Response, user: User, remember: bool) -> None:
    s = get_settings()
    token, max_age = create_session_token(user.id, user.token_version, remember)
    response.set_cookie(
        s.cookie_name,
        token,
        max_age=max_age if remember else None,  # session cookie unless "remember me"
        httponly=True,
        secure=s.cookie_secure,
        samesite=s.cookie_samesite,
        path="/",
    )


@router.post("/signup", response_model=SignUpOut, status_code=201, dependencies=limited)
def sign_up(body: SignUpRequest, response: Response, db: Session = Depends(get_db)):
    user = auth_service.register(db, full_name=body.full_name, email=body.email, password=body.password)
    if get_settings().require_email_verification:
        return {
            "verification_required": True,
            "message": "Account created. Check your email and click the verification link to sign in.",
        }
    _set_session_cookie(response, user, remember=False)
    return {"verification_required": False, "message": "Account created.", "user": user}


@router.post("/signin", response_model=UserOut, dependencies=limited)
def sign_in(body: SignInRequest, response: Response, db: Session = Depends(get_db)):
    user = auth_service.authenticate(db, email=body.email, password=body.password)
    _set_session_cookie(response, user, remember=body.remember_me)
    return user


@router.post("/signout", response_model=MessageOut)
def sign_out(response: Response):
    s = get_settings()
    response.delete_cookie(s.cookie_name, path="/", httponly=True, secure=s.cookie_secure, samesite=s.cookie_samesite)
    return {"message": "Signed out."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UpdateProfileRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return auth_service.update_profile(db, user, full_name=body.full_name)


@router.post("/change-password", response_model=MessageOut, dependencies=limited)
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.change_password(
        db, user, current_password=body.current_password, new_password=body.new_password
    )
    # Keep this device signed in with a fresh token; other devices are signed out.
    _set_session_cookie(response, user, remember=False)
    return {"message": "Password changed."}


@router.post("/forgot-password", response_model=MessageOut, dependencies=limited)
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    auth_service.request_password_reset(db, body.email)
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", response_model=MessageOut, dependencies=limited)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    auth_service.reset_password(db, token=body.token, password=body.password)
    return {"message": "Password updated. You can now sign in."}


@router.post("/verify-email", response_model=MessageOut, dependencies=limited)
def verify_email(body: VerifyEmailRequest, db: Session = Depends(get_db)):
    auth_service.verify_email(db, body.token)
    return {"message": "Email verified."}


@router.post("/resend-verification", response_model=MessageOut, dependencies=limited)
def resend_verification(body: ResendVerificationRequest, db: Session = Depends(get_db)):
    auth_service.resend_verification(db, body.email)
    return {"message": "If that account needs verification, a new link has been sent."}
