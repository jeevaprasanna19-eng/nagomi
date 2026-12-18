"""User personalization and theme settings routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.middleware.auth import get_current_user
from app.models.user import User, UserSettings
from app.schemas.settings import SettingsOut, SettingsUpdate, UserPreferences

router = APIRouter(prefix="/api/settings", tags=["Settings"])


def _ensure_user_settings(
    db: Session, user_id: str, settings_cfg: Settings
) -> UserSettings:
    record = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if record:
        return record
    record = UserSettings(
        user_id=user_id,
        theme="nagomi-default",
        preferences=UserPreferences(
            context_window_budget=settings_cfg.CONTEXT_MAX_TOKENS,
            recent_messages_limit=settings_cfg.CONTEXT_RECENT_MESSAGES_LIMIT,
            enable_thinking=settings_cfg.NVIDIA_ENABLE_THINKING,
        ).model_dump(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("", response_model=SettingsOut)
def get_user_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings_cfg: Settings = Depends(get_settings),
) -> SettingsOut:
    """Retrieve authenticated user's theme and AI context preferences."""
    record = _ensure_user_settings(db, current_user.id, settings_cfg)
    return SettingsOut(
        id=record.id,
        user_id=record.user_id,
        theme=record.theme,
        preferences=UserPreferences(**(record.preferences or {})),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.patch("", response_model=SettingsOut)
def update_user_settings(
    payload: SettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings_cfg: Settings = Depends(get_settings),
) -> SettingsOut:
    """Update authenticated user's settings."""
    record = _ensure_user_settings(db, current_user.id, settings_cfg)
    if payload.theme is not None:
        record.theme = payload.theme
    if payload.preferences is not None:
        record.preferences = payload.preferences.model_dump()
    record.updated_at = datetime.now(timezone.utc)
    db.add(record)
    db.commit()
    db.refresh(record)
    return SettingsOut(
        id=record.id,
        user_id=record.user_id,
        theme=record.theme,
        preferences=UserPreferences(**(record.preferences or {})),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
