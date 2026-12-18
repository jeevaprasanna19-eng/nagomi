"""Pydantic schemas for conversations, messages, streaming, and summaries."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Create a new conversation thread."""

    title: str = Field(default="New Conversation", min_length=1, max_length=255)


class ConversationUpdate(BaseModel):
    """Rename an existing conversation."""

    title: str = Field(..., min_length=1, max_length=255)


class MessageAttachmentOut(BaseModel):
    """Compact uploaded file reference attached to a message."""

    id: str
    original_filename: str
    content_type: str
    file_ext: str
    size_bytes: int
    extraction_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    """Serialized conversation message."""

    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime
    updated_at: datetime
    status: str
    parent_message_id: Optional[str] = None
    branch_index: int = 0
    is_active: bool = True
    feedback: Optional[str] = None
    model_name: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    reasoning_content: Optional[str] = None
    error_message: Optional[str] = None
    attachments: List[MessageAttachmentOut] = []

    model_config = {"from_attributes": True}


class ConversationSummaryOut(BaseModel):
    """Serialized conversation summary checkpoint."""

    id: str
    conversation_id: str
    summary: str
    covered_until_message_id: Optional[str] = None
    summarized_message_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    """Conversation list item."""

    id: str
    title: str
    summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0

    model_config = {"from_attributes": True}


class ConversationDetailOut(ConversationOut):
    """Conversation with ordered messages and summaries."""

    messages: List[MessageOut] = []
    summaries: List[ConversationSummaryOut] = []


class MessageCreateRequest(BaseModel):
    """Create a standalone user message in a conversation."""

    content: str = Field(..., min_length=1, max_length=32000)
    attachment_ids: List[str] = Field(default_factory=list)
    parent_message_id: Optional[str] = None


class MessageEditRequest(BaseModel):
    """Edit a user message and mark downstream active branch messages superseded."""

    content: str = Field(..., min_length=1, max_length=32000)


class MessageFeedbackRequest(BaseModel):
    """Set or clear user feedback on an AI response."""

    feedback: Optional[Literal["up", "down"]] = None


class RegenerateRequest(BaseModel):
    """Optional parameters when regenerating an AI response."""

    enable_thinking: Optional[bool] = None


class ChatStreamRequest(BaseModel):
    """Unified payload for SSE streaming completions, edits, and regenerations."""

    conversation_id: Optional[str] = None
    content: Optional[str] = Field(default=None, max_length=32000)
    attachment_ids: List[str] = Field(default_factory=list)
    edit_message_id: Optional[str] = None
    regenerate_message_id: Optional[str] = None
    enable_thinking: Optional[bool] = None
