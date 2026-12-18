"""User-controlled memory CRUD, search, and approval suggestion routes."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.middleware.auth import get_current_user
from app.models.conversation import Conversation
from app.models.memory import Memory
from app.models.user import User
from app.schemas.auth import MessageDetailResponse
from app.schemas.memory import (
    MemoryCreate,
    MemoryOut,
    MemorySuggestRequest,
    MemorySuggestionOut,
    MemoryUpdate,
)
from app.services.memory_service import extract_memory_suggestions

router = APIRouter(prefix="/api/memories", tags=["Memories"])


def _get_owned_memory(db: Session, memory_id: str, user_id: str) -> Memory:
    mem = (
        db.query(Memory)
        .filter(Memory.id == memory_id, Memory.user_id == user_id)
        .first()
    )
    if not mem:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Memory not found.",
        )
    return mem


@router.get("", response_model=List[MemoryOut])
def list_memories(
    search: Optional[str] = Query(default=None),
    approved: Optional[bool] = Query(default=None),
    category: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MemoryOut]:
    """List memories belonging exclusively to the authenticated user."""
    query = db.query(Memory).filter(Memory.user_id == current_user.id)
    if approved is not None:
        query = query.filter(Memory.approved.is_(approved))
    if category:
        query = query.filter(Memory.memory_category == category)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(Memory.memory_content.ilike(pattern))

    records = query.order_by(Memory.updated_at.desc()).all()
    return [MemoryOut.model_validate(m) for m in records]


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemoryOut:
    """Create a user-scoped memory record."""
    if payload.source_conversation_id:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.id == payload.source_conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Source conversation not found.",
            )

    record = Memory(
        user_id=current_user.id,
        memory_content=payload.memory_content.strip(),
        memory_category=payload.memory_category,
        approved=payload.approved,
        source_conversation_id=payload.source_conversation_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return MemoryOut.model_validate(record)


@router.patch("/{memory_id}", response_model=MemoryOut)
def update_memory(
    memory_id: str,
    payload: MemoryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemoryOut:
    """Update, edit, or approve/reject an existing user memory."""
    record = _get_owned_memory(db, memory_id, current_user.id)
    if payload.memory_content is not None:
        cleaned = payload.memory_content.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Memory content must be at least 2 characters.",
            )
        record.memory_content = cleaned
    if payload.memory_category is not None:
        record.memory_category = payload.memory_category
    if payload.approved is not None:
        record.approved = payload.approved
    record.updated_at = datetime.now(timezone.utc)
    db.add(record)
    db.commit()
    db.refresh(record)
    return MemoryOut.model_validate(record)


@router.delete("/{memory_id}", response_model=MessageDetailResponse)
def delete_memory(
    memory_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Delete a user-owned memory record."""
    record = _get_owned_memory(db, memory_id, current_user.id)
    db.delete(record)
    db.commit()
    return MessageDetailResponse(message="Memory deleted.")


@router.post("/suggest", response_model=List[MemorySuggestionOut])
def suggest_memories(
    payload: MemorySuggestRequest,
    _current_user: User = Depends(get_current_user),
) -> List[MemorySuggestionOut]:
    """Suggest candidate memory items without persisting until explicitly approved."""
    return extract_memory_suggestions(payload.text)
