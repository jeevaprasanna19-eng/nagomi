"""Authentication, profile, and password management API routes."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_token,
    needs_password_rehash,
    rate_limiter,
    validate_password_strength,
    verify_password,
)
from app.database.session import get_db
from app.middleware.auth import (
    clear_auth_cookie,
    ensure_utc,
    get_current_session_and_user,
    get_current_user,
    set_auth_cookie,
)
from app.models.user import PasswordResetToken, User, UserSession, UserSettings
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MessageDetailResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _client_key(request: Request, suffix: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{host}:{suffix}"


def _issue_session(
    db: Session,
    response: Response,
    user: User,
    remember_me: bool,
    settings: Settings,
) -> AuthResponse:
    delta = (
        timedelta(days=settings.REMEMBER_ME_EXPIRE_DAYS)
        if remember_me
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    jti = str(uuid.uuid4())
    token, expires_at = create_access_token(
        user_id=user.id, jti=jti, expires_delta=delta, settings=settings
    )

    db_session = UserSession(
        user_id=user.id,
        token_jti=jti,
        remember_me=remember_me,
        expires_at=expires_at,
    )
    db.add(db_session)
    db.commit()

    set_auth_cookie(response, token, delta, remember_me=remember_me, settings=settings)
    return AuthResponse(
        user=UserOut.model_validate(user),
        access_token=token,
        expires_at=expires_at,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Register a new user account with Argon2id password hashing."""
    if not payload.accept_terms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must accept the terms and conditions to register.",
        )

    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    strength_error = validate_password_strength(payload.password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    default_settings = UserSettings(
        user_id=user.id,
        theme="nagomi-default",
        preferences={
            "preferred_language": "English",
            "response_style": "balanced",
            "context_window_budget": settings.CONTEXT_MAX_TOKENS,
            "recent_messages_limit": settings.CONTEXT_RECENT_MESSAGES_LIMIT,
            "enable_memory": True,
            "enable_auto_summary": True,
            "enable_thinking": settings.NVIDIA_ENABLE_THINKING,
        },
    )
    db.add(default_settings)
    db.commit()
    db.refresh(user)

    return _issue_session(db, response, user, remember_me=False, settings=settings)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Authenticate an existing user with sliding-window login rate limiting."""
    rate_key = _client_key(request, f"login:{payload.email}")
    allowed, retry_after = rate_limiter.check_and_record(
        rate_key,
        max_attempts=settings.LOGIN_RATE_LIMIT_ATTEMPTS,
        window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.add(user)

    rate_limiter.reset(rate_key)
    return _issue_session(db, response, user, remember_me=payload.remember_me, settings=settings)


@router.post("/logout", response_model=MessageDetailResponse)
def logout(
    response: Response,
    session_bundle: tuple[User, UserSession] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageDetailResponse:
    """Revoke current session and clear cookie."""
    _, current_session = session_bundle
    current_session.revoked_at = datetime.now(timezone.utc)
    db.add(current_session)
    db.commit()
    clear_auth_cookie(response, settings=settings)
    return MessageDetailResponse(message="Logged out successfully.")


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return authenticated user profile."""
    return UserOut.model_validate(current_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ForgotPasswordResponse:
    """Issue a hashed one-time password reset token without leaking email existence."""
    rate_key = _client_key(request, f"reset:{payload.email}")
    allowed, retry_after = rate_limiter.check_and_record(
        rate_key,
        max_attempts=5,
        window_seconds=300,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many reset requests. Please wait {retry_after} seconds.",
        )

    user = db.query(User).filter(User.email == payload.email).first()
    dev_token = None
    if user:
        raw_token, token_digest = generate_reset_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
        )
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_digest,
            expires_at=expires_at,
        )
        db.add(reset_record)
        db.commit()
        if settings.APP_ENV == "development" and settings.EXPOSE_RESET_TOKEN_IN_DEV:
            dev_token = raw_token

    return ForgotPasswordResponse(
        message="If an account exists for that email, a password reset token has been generated.",
        reset_token=dev_token,
    )


@router.post("/reset-password", response_model=MessageDetailResponse)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Verify reset token, update Argon2id password hash, and revoke active sessions."""
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    strength_error = validate_password_strength(payload.new_password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    token_digest = hash_token(payload.token)
    reset_record = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_digest)
        .first()
    )
    now = datetime.now(timezone.utc)
    if (
        not reset_record
        or reset_record.used_at is not None
        or ensure_utc(reset_record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid or has expired.",
        )

    user = db.query(User).filter(User.id == reset_record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Associated account not found.",
        )

    user.password_hash = hash_password(payload.new_password)
    reset_record.used_at = now

    # Revoke all existing sessions after password reset
    db.query(UserSession).filter(
        UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
    ).update({"revoked_at": now})

    db.add(user)
    db.add(reset_record)
    db.commit()
    return MessageDetailResponse(message="Password has been reset successfully.")


@router.patch("/profile", response_model=UserOut)
def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update authenticated user's display name."""
    current_user.full_name = payload.full_name
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/change-password", response_model=MessageDetailResponse)
def change_password(
    payload: ChangePasswordRequest,
    session_bundle: tuple[User, UserSession] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Change authenticated user password and revoke other sessions."""
    user, current_session = session_bundle
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New passwords do not match.",
        )

    strength_error = validate_password_strength(payload.new_password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(payload.new_password)
    db.add(user)

    # Revoke other sessions while keeping current session valid
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.id != current_session.id,
        UserSession.revoked_at.is_(None),
    ).update({"revoked_at": now})

    db.commit()
    return MessageDetailResponse(message="Password changed successfully.")
