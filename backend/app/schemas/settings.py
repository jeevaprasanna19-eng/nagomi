"""Pydantic schemas for user settings and preferences."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class UserPreferences(BaseModel):
    """Structured personalization and context settings for a user."""

    preferred_language: str = Field(default="English", max_length=64)
    response_style: Literal["balanced", "concise", "detailed", "technical"] = "balanced"
    context_window_budget: int = Field(default=16000, ge=2000, le=128000)
    recent_messages_limit: int = Field(default=12, ge=2, le=50)
    enable_memory: bool = True
    enable_auto_summary: bool = True
    enable_thinking: bool = False


class SettingsOut(BaseModel):
    """Serialized user settings record."""

    id: str
    user_id: str
    theme: str
    preferences: UserPreferences
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SettingsUpdate(BaseModel):
    """Update user theme or personalization preferences."""

    theme: Optional[Literal["nagomi-default"]] = None
    preferences: Optional[UserPreferences] = None
