"""Pydantic schemas for user memories."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

MemoryCategory = Literal[
    "language",
    "style",
    "project",
    "technical",
    "instruction",
    "general",
]


class MemoryCreate(BaseModel):
    """Create a user memory entry."""

    memory_content: str = Field(..., min_length=2, max_length=1000)
    memory_category: MemoryCategory = "general"
    approved: bool = True
    source_conversation_id: Optional[str] = None


class MemoryUpdate(BaseModel):
    """Update or approve/unapprove an existing memory."""

    memory_content: Optional[str] = Field(default=None, min_length=2, max_length=1000)
    memory_category: Optional[MemoryCategory] = None
    approved: Optional[bool] = None


class MemoryOut(BaseModel):
    """Serialized memory record."""

    id: str
    memory_content: str
    memory_category: str
    approved: bool
    source_conversation_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemorySuggestRequest(BaseModel):
    """Explicit candidate memory extracted for user confirmation."""

    conversation_id: Optional[str] = None
    text: str = Field(..., min_length=2, max_length=4000)


class MemorySuggestionOut(BaseModel):
    """Suggested memory item awaiting explicit user approval."""

    memory_content: str
    memory_category: MemoryCategory
