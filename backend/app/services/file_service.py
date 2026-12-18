"""File validation, safe storage, text extraction, and chunking service."""

import io
import os
import re
import uuid
from pathlib import Path
from typing import Optional, Tuple

from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.conversation import Conversation
from app.models.file import DocumentChunk, UploadedFile
from app.utils.tokens import chunk_text, estimate_tokens

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx", ".png", ".jpg", ".jpeg"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
MIME_FALLBACKS = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def sanitize_original_filename(filename: str) -> str:
    """Return a clean basename safe for display without path separators."""
    base = os.path.basename(filename or "uploaded_file").strip()
    cleaned = re.sub(r"[^\w.\- ]+", "_", base)
    return cleaned[:200] or "uploaded_file"


def _extract_pdf_text(raw_bytes: bytes) -> str:
    if not raw_bytes.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file signature.",
        )
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                pages_text.append(txt.strip())
        return "\n\n".join(pages_text)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to extract text from PDF: {exc}",
        ) from exc


def _extract_docx_text(raw_bytes: bytes) -> str:
    try:
        doc = DocxDocument(io.BytesIO(raw_bytes))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n\n".join(parts)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to extract text from DOCX document: {exc}",
        ) from exc


def _extract_txt_text(raw_bytes: bytes) -> str:
    if b"\x00" in raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid text file: binary null bytes detected.",
        )
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1", errors="replace")


def _validate_image(raw_bytes: bytes) -> None:
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except (UnidentifiedImageError, Exception) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        ) from exc


async def process_and_store_upload(
    db: Session,
    user_id: str,
    upload: UploadFile,
    conversation_id: Optional[str] = None,
    settings: Optional[Settings] = None,
) -> Tuple[UploadedFile, int]:
    """Validate, safely persist, extract text, and chunk an uploaded file."""
    cfg = settings or get_settings()
    safe_name = sanitize_original_filename(upload.filename or "file")
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file format '{ext or 'unknown'}'. "
                "Supported formats: PDF, TXT, DOCX, PNG, JPG, JPEG."
            ),
        )

    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .first()
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target conversation not found.",
            )

    raw_bytes = await upload.read()
    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if size_bytes > cfg.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum upload limit of {cfg.MAX_UPLOAD_SIZE_MB} MB.",
        )

    extracted_text: Optional[str] = None
    extraction_status = "processed"
    if ext in IMAGE_EXTENSIONS:
        _validate_image(raw_bytes)
        extraction_status = "image_only"
    elif ext == ".pdf":
        extracted_text = _extract_pdf_text(raw_bytes)
        if not extracted_text.strip():
            extraction_status = "no_text_extracted"
    elif ext == ".docx":
        extracted_text = _extract_docx_text(raw_bytes)
        if not extracted_text.strip():
            extraction_status = "no_text_extracted"
    elif ext == ".txt":
        extracted_text = _extract_txt_text(raw_bytes)

    user_dir = cfg.resolved_upload_dir / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    storage_path = (user_dir / stored_filename).resolve()
    storage_path.write_bytes(raw_bytes)

    content_type = upload.content_type or MIME_FALLBACKS.get(ext, "application/octet-stream")
    record = UploadedFile(
        user_id=user_id,
        conversation_id=conversation_id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        storage_path=str(storage_path),
        content_type=content_type,
        file_ext=ext,
        size_bytes=size_bytes,
        extracted_text=extracted_text,
        extraction_status=extraction_status,
    )
    db.add(record)
    db.flush()

    chunk_count = 0
    if extracted_text and extracted_text.strip():
        chunks = chunk_text(extracted_text)
        for idx, text_segment in enumerate(chunks):
            chunk_row = DocumentChunk(
                file_id=record.id,
                chunk_index=idx,
                content=text_segment,
                token_count=estimate_tokens(text_segment),
            )
            db.add(chunk_row)
            chunk_count += 1

    db.commit()
    db.refresh(record)
    return record, chunk_count
