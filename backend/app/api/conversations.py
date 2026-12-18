"""Conversation and message persistence, branching, editing, and regeneration routes."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.database.session import get_db
from app.middleware.auth import get_current_user
from app.models.conversation import Conversation, Message
from app.models.file import UploadedFile
from app.models.user import User
from app.schemas.auth import MessageDetailResponse
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetailOut,
    ConversationOut,
    ConversationSummaryOut,
    ConversationUpdate,
    MessageCreateRequest,
    MessageEditRequest,
    MessageFeedbackRequest,
    MessageOut,
    RegenerateRequest,
)
from app.services.context_service import ContextEngineeringService
from app.services.dependencies import get_context_service, get_llm_service
from app.services.llm_service import LLMServiceError, NemotronLLMService
from app.utils.tokens import estimate_tokens

router = APIRouter(tags=["Conversations & Messages"])


def get_owned_conversation(
    db: Session, conversation_id: str, user_id: str
) -> Conversation:
    """Fetch conversation while enforcing user ownership."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
        .first()
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return conv


def get_owned_message(db: Session, message_id: str, user_id: str) -> Message:
    """Fetch message while enforcing conversation owner isolation."""
    msg = (
        db.query(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .options(joinedload(Message.attachments))
        .filter(Message.id == message_id, Conversation.user_id == user_id)
        .first()
    )
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found.",
        )
    return msg


def _conversation_to_out(db: Session, conv: Conversation) -> ConversationOut:
    count = (
        db.query(func.count(Message.id))
        .filter(
            Message.conversation_id == conv.id,
            Message.is_active.is_(True),
            Message.status != "superseded",
        )
        .scalar()
        or 0
    )
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=int(count),
    )


@router.post(
    "/api/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    """Create a new persistent conversation owned by the current user."""
    conv = Conversation(user_id=current_user.id, title=payload.title.strip())
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _conversation_to_out(db, conv)


@router.get("/api/conversations", response_model=List[ConversationOut])
def list_conversations(
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConversationOut]:
    """List user conversations ordered by recent activity, with optional title search."""
    query = db.query(Conversation).filter(Conversation.user_id == current_user.id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(Conversation.title.ilike(pattern))

    conversations = query.order_by(Conversation.updated_at.desc()).all()
    return [_conversation_to_out(db, conv) for conv in conversations]


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailOut:
    """Retrieve a conversation with its active message history and summaries."""
    conv = get_owned_conversation(db, conversation_id, current_user.id)
    messages = (
        db.query(Message)
        .options(joinedload(Message.attachments))
        .filter(
            Message.conversation_id == conv.id,
            Message.is_active.is_(True),
            Message.status != "superseded",
        )
        .order_by(Message.created_at.asc())
        .all()
    )
    return ConversationDetailOut(
        id=conv.id,
        title=conv.title,
        summary=conv.summary,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(messages),
        messages=[MessageOut.model_validate(m) for m in messages],
        summaries=[ConversationSummaryOut.model_validate(s) for s in conv.summaries],
    )


@router.patch("/api/conversations/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    """Rename a user-owned conversation."""
    conv = get_owned_conversation(db, conversation_id, current_user.id)
    cleaned = payload.title.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation title cannot be empty.",
        )
    conv.title = cleaned
    conv.updated_at = datetime.now(timezone.utc)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _conversation_to_out(db, conv)


@router.delete("/api/conversations/{conversation_id}", response_model=MessageDetailResponse)
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Delete a user-owned conversation and cascade its messages/summaries."""
    conv = get_owned_conversation(db, conversation_id, current_user.id)
    db.delete(conv)
    db.commit()
    return MessageDetailResponse(message="Conversation deleted.")


@router.get("/api/conversations/{conversation_id}/messages", response_model=List[MessageOut])
def list_messages(
    conversation_id: str,
    include_superseded: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MessageOut]:
    """Retrieve messages for a conversation in chronological order."""
    conv = get_owned_conversation(db, conversation_id, current_user.id)
    query = (
        db.query(Message)
        .options(joinedload(Message.attachments))
        .filter(Message.conversation_id == conv.id)
    )
    if not include_superseded:
        query = query.filter(Message.is_active.is_(True), Message.status != "superseded")
    messages = query.order_by(Message.created_at.asc()).all()
    return [MessageOut.model_validate(m) for m in messages]


@router.post(
    "/api/conversations/{conversation_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
def create_message(
    conversation_id: str,
    payload: MessageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Persist a user message and link optional uploaded files."""
    conv = get_owned_conversation(db, conversation_id, current_user.id)
    msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.content.strip(),
        status="completed",
        parent_message_id=payload.parent_message_id,
        is_active=True,
    )
    db.add(msg)
    db.flush()

    if payload.attachment_ids:
        files = (
            db.query(UploadedFile)
            .filter(
                UploadedFile.user_id == current_user.id,
                UploadedFile.id.in_(payload.attachment_ids),
            )
            .all()
        )
        for f in files:
            f.conversation_id = conv.id
            f.message_id = msg.id
            db.add(f)

    conv.updated_at = datetime.now(timezone.utc)
    db.add(conv)
    db.commit()
    db.refresh(msg)
    msg = get_owned_message(db, msg.id, current_user.id)
    return MessageOut.model_validate(msg)


@router.patch("/api/messages/{message_id}", response_model=MessageOut)
def edit_message(
    message_id: str,
    payload: MessageEditRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Edit a user message and mark downstream active messages as superseded."""
    msg = get_owned_message(db, message_id, current_user.id)
    if msg.role != "user":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only user messages can be edited.",
        )

    cleaned = payload.content.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content cannot be empty.",
        )

    now = datetime.now(timezone.utc)
    msg.content = cleaned
    msg.updated_at = now
    db.add(msg)

    # Mark subsequent active turns in this conversation as superseded (preserving history)
    db.query(Message).filter(
        Message.conversation_id == msg.conversation_id,
        Message.id != msg.id,
        Message.is_active.is_(True),
        or_(
            Message.created_at > msg.created_at,
            Message.parent_message_id == msg.id,
        ),
    ).update({"status": "superseded", "is_active": False, "updated_at": now})

    conv = get_owned_conversation(db, msg.conversation_id, current_user.id)
    conv.updated_at = now
    db.add(conv)
    db.commit()

    updated = get_owned_message(db, msg.id, current_user.id)
    return MessageOut.model_validate(updated)


@router.delete("/api/messages/{message_id}", response_model=MessageDetailResponse)
def delete_message(
    message_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageDetailResponse:
    """Delete a specific message from a user-owned conversation."""
    msg = get_owned_message(db, message_id, current_user.id)
    db.delete(msg)
    db.commit()
    return MessageDetailResponse(message="Message deleted.")


@router.patch("/api/messages/{message_id}/feedback", response_model=MessageOut)
def set_message_feedback(
    message_id: str,
    payload: MessageFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Attach thumbs-up or thumbs-down feedback to an assistant message."""
    msg = get_owned_message(db, message_id, current_user.id)
    if msg.role != "assistant":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Feedback can only be submitted for AI responses.",
        )
    msg.feedback = payload.feedback
    msg.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()
    return MessageOut.model_validate(get_owned_message(db, msg.id, current_user.id))


@router.post("/api/messages/{message_id}/activate", response_model=List[MessageOut])
def activate_message_branch(
    message_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MessageOut]:
    """Activate an alternate assistant response branch while deactivating siblings."""
    target = get_owned_message(db, message_id, current_user.id)
    if target.role != "assistant":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only assistant response branches can be switched.",
        )

    if target.parent_message_id:
        siblings = (
            db.query(Message)
            .filter(
                Message.conversation_id == target.conversation_id,
                Message.parent_message_id == target.parent_message_id,
                Message.role == "assistant",
            )
            .all()
        )
        for sib in siblings:
            sib.is_active = sib.id == target.id
            db.add(sib)
    else:
        target.is_active = True
        db.add(target)

    db.commit()
    messages = (
        db.query(Message)
        .options(joinedload(Message.attachments))
        .filter(Message.conversation_id == target.conversation_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return [MessageOut.model_validate(m) for m in messages]


@router.post("/api/messages/{message_id}/regenerate", response_model=MessageOut)
async def regenerate_message(
    message_id: str,
    payload: RegenerateRequest = RegenerateRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_service: NemotronLLMService = Depends(get_llm_service),
    context_service: ContextEngineeringService = Depends(get_context_service),
) -> MessageOut:
    """Non-streaming regeneration creating a new active branch while preserving the original."""
    target = get_owned_message(db, message_id, current_user.id)
    if target.role != "assistant":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Regenerate must target an assistant message.",
        )

    conv = get_owned_conversation(db, target.conversation_id, current_user.id)
    parent_user: Optional[Message] = None
    if target.parent_message_id:
        parent_user = (
            db.query(Message)
            .filter(Message.id == target.parent_message_id, Message.conversation_id == conv.id)
            .first()
        )
    if not parent_user:
        parent_user = (
            db.query(Message)
            .filter(
                Message.conversation_id == conv.id,
                Message.role == "user",
                Message.created_at <= target.created_at,
                Message.is_active.is_(True),
            )
            .order_by(Message.created_at.desc())
            .first()
        )
    if not parent_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot regenerate without an associated user prompt.",
        )

    # Preserve prior response(s) as inactive branch variants
    max_branch = (
        db.query(func.max(Message.branch_index))
        .filter(
            Message.conversation_id == conv.id,
            Message.parent_message_id == parent_user.id,
            Message.role == "assistant",
        )
        .scalar()
    )
    next_branch = (max_branch if max_branch is not None else 0) + 1

    db.query(Message).filter(
        Message.conversation_id == conv.id,
        Message.parent_message_id == parent_user.id,
        Message.role == "assistant",
    ).update({"is_active": False})
    db.commit()

    attachment_ids = [att.id for att in parent_user.attachments]
    assembled = await context_service.assemble_context(
        db=db,
        user=current_user,
        conversation=conv,
        current_user_message=parent_user,
        attachment_ids=attachment_ids,
    )

    try:
        result = await llm_service.chat_completion(
            messages=assembled.messages,
            enable_thinking=payload.enable_thinking,
        )
    except LLMServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    new_assistant = Message(
        conversation_id=conv.id,
        role="assistant",
        content=result.content,
        status="completed",
        parent_message_id=parent_user.id,
        branch_index=next_branch,
        is_active=True,
        model_name=result.model,
        prompt_tokens=result.prompt_tokens or assembled.estimated_prompt_tokens,
        completion_tokens=result.completion_tokens or estimate_tokens(result.content),
        total_tokens=result.total_tokens
        or (assembled.estimated_prompt_tokens + estimate_tokens(result.content)),
        reasoning_content=result.reasoning_content,
    )
    conv.updated_at = datetime.now(timezone.utc)
    db.add(new_assistant)
    db.add(conv)
    db.commit()

    return MessageOut.model_validate(get_owned_message(db, new_assistant.id, current_user.id))
