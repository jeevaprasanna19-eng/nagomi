"""File upload, metadata retrieval, preview, and deletion routes."""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.middleware.auth import get_current_user
from app.models.file import DocumentChunk, UploadedFile
from app.models.user import User
from app.schemas.auth import MessageDetailResponse
from app.schemas.file import UploadedFileOut
from app.services.file_service import process_and_store_upload

router = APIRouter(prefix="/api/files", tags=["Files"])


def _to_file_out(db: Session, record: UploadedFile) -> UploadedFileOut:
    chunk_count = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.file_id == record.id)
        .scalar()
        or 0
    )
    preview = None
    if record.extracted_text:
        preview = record.extracted_text[:400]
        if len(record.extracted_text) > 400:
            preview += "..."
    return UploadedFileOut(
        id=record.id,
        original_filename=record.original_filename,
        content_type=record.content_type,
        file_ext=record.file_ext,
        size_bytes=record.size_bytes,
        extraction_status=record.extraction_status,
        extracted_preview=preview,
        chunk_count=int(chunk_count),
        conversation_id=record.conversation_id,
        message_id=record.message_id,
        created_at=record.created_at,
    )


def _get_owned_file(db: Session, file_id: str, user_id: str) -> UploadedFile:
    record = (
        db.query(UploadedFile)
        .filter(UploadedFile.id == file_id, UploadedFile.user_id == user_id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found.",
        )
    return record


@router.post("/upload", response_model=UploadedFileOut, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    conversation_id: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadedFileOut:
    """Validate, store, extract text, and chunk an uploaded document or image."""
    record, _chunk_count = await process_and_store_upload(
        db=db,
        user_id=current_user.id,
        upload=file,
        conversation_id=conversation_id,
        settings=settings,
    )
    return _to_file_out(db, record)


@router.get("/{file_id}", response_model=UploadedFileOut)
def get_file_metadata(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadedFileOut:
    """Retrieve metadata and text preview for an uploaded file owned by the user."""
    record = _get_owned_file(db, file_id, current_user.id)
    return _to_file_out(db, record)


@router.get("/{file_id}/content")
def download_file_content(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Serve stored file safely for authenticated owner preview/download."""
    record = _get_owned_file(db, file_id, current_user.id)
    path = Path(record.storage_path)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file content could not be found.",
        )
    return FileResponse(
        path=path,
        media_type=record.content_type,
        filename=record.original_filename,
    )


@router.delete("/{file_id}", response_model=MessageDetailResponse)
def delete_file(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Delete file metadata, document chunks, and stored file from disk."""
    record = _get_owned_file(db, file_id, current_user.id)
    path = Path(record.storage_path)
    if path.exists():
        path.unlink(missing_ok=True)
    db.delete(record)
    db.commit()
    return MessageDetailResponse(message="File deleted.")
