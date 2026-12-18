"""Pydantic schemas for uploaded files and extracted document chunks."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class UploadedFileOut(BaseModel):
    """Serialized metadata for an uploaded file."""

    id: str
    original_filename: str
    content_type: str
    file_ext: str
    size_bytes: int
    extraction_status: str
    extracted_preview: Optional[str] = None
    chunk_count: int = 0
    conversation_id: Optional[str] = None
    message_id: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
