"""Authentication dependencies, cookie helpers, and datetime utilities."""

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User, UserSession

bearer_scheme = HTTPBearer(auto_error=False)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive/aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def extract_raw_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
    cookie_token: Optional[str],
) -> Optional[str]:
    """Read JWT from Bearer header first, falling back to HttpOnly session cookie."""
    if credentials and credentials.credentials:
        return credentials.credentials
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return None


def set_auth_cookie(
    response: Response,
    token: str,
    expires_delta: timedelta,
    remember_me: bool,
    settings: Optional[Settings] = None,
) -> None:
    """Attach HttpOnly session cookie on auth responses."""
    cfg = settings or get_settings()
    cookie_kwargs = {
        "key": cfg.AUTH_COOKIE_NAME,
        "value": token,
        "httponly": True,
        "secure": cfg.COOKIE_SECURE,
        "samesite": "lax",
        "path": "/",
    }
    if remember_me:
        cookie_kwargs["max_age"] = int(expires_delta.total_seconds())
    response.set_cookie(**cookie_kwargs)


def clear_auth_cookie(
    response: Response,
    settings: Optional[Settings] = None,
) -> None:
    """Delete authentication cookie."""
    cfg = settings or get_settings()
    response.delete_cookie(
        key=cfg.AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
    )


def get_current_session_and_user(
    request: Request,
    response: Response,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    nagomi_session: Optional[str] = Cookie(default=None),
) -> tuple[User, UserSession]:
    """Authenticate request via JWT + active DB session validation."""
    raw_token = extract_raw_token(request, credentials, nagomi_session)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(raw_token, settings=settings)
    except jwt.ExpiredSignatureError:
        clear_auth_cookie(response, settings=settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    jti = payload.get("jti")
    if not user_id or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed authentication token.",
        )

    session_record = (
        db.query(UserSession)
        .filter(UserSession.token_jti == jti, UserSession.user_id == user_id)
        .first()
    )
    if not session_record or session_record.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active. Please sign in again.",
        )

    if ensure_utc(session_record.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )

    return user, session_record


def get_current_user(
    session_bundle: tuple[User, UserSession] = Depends(get_current_session_and_user),
) -> User:
    """Return authenticated User model."""
    return session_bundle[0]
