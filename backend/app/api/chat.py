"""Server-Sent Events (SSE) real-time AI streaming chat endpoint."""

import asyncio
import json
from datetime import datetime, timezone
from typing import AsyncIterator, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.conversations import get_owned_conversation, get_owned_message
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.middleware.auth import get_current_user
from app.models.conversation import Conversation, Message
from app.models.file import UploadedFile
from app.models.user import User
from app.schemas.conversation import ChatStreamRequest, MessageOut
from app.services.context_service import ContextEngineeringService
from app.services.dependencies import get_context_service, get_llm_service
from app.services.llm_service import LLMServiceError, NemotronLLMService
from app.utils.tokens import estimate_tokens

router = APIRouter(prefix="/api/chat", tags=["AI Streaming"])


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


def _derive_title(text: str) -> str:
    words = " ".join(text.strip().split())
    if not words:
        return "New Conversation"
    if len(words) <= 52:
        return words
    return words[:49].rstrip() + "..."


@router.post("/stream")
async def stream_chat(
    payload: ChatStreamRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_service: NemotronLLMService = Depends(get_llm_service),
    context_service: ContextEngineeringService = Depends(get_context_service),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream real-time Nemotron 3 Ultra completion via Server-Sent Events."""
    now = datetime.now(timezone.utc)

    conversation: Conversation
    user_message: Message
    attachment_ids: List[str] = list(payload.attachment_ids or [])
    next_branch_index = 0

    # Branch 1: Edit an existing user message and regenerate downstream response
    if payload.edit_message_id:
        user_message = get_owned_message(db, payload.edit_message_id, current_user.id)
        if user_message.role != "user":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="edit_message_id must point to a user message.",
            )
        if not payload.content or not payload.content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Edited message content cannot be empty.",
            )
        conversation = get_owned_conversation(db, user_message.conversation_id, current_user.id)
        user_message.content = payload.content.strip()
        user_message.updated_at = now
        db.add(user_message)

        # Mark downstream active messages superseded while preserving history
        db.query(Message).filter(
            Message.conversation_id == conversation.id,
            Message.id != user_message.id,
            Message.is_active.is_(True),
            or_(
                Message.created_at > user_message.created_at,
                Message.parent_message_id == user_message.id,
            ),
        ).update({"status": "superseded", "is_active": False, "updated_at": now})
        db.commit()

        attachment_ids = attachment_ids or [att.id for att in user_message.attachments]
        max_branch = (
            db.query(func.max(Message.branch_index))
            .filter(
                Message.conversation_id == conversation.id,
                Message.parent_message_id == user_message.id,
                Message.role == "assistant",
            )
            .scalar()
        )
        next_branch_index = (max_branch if max_branch is not None else -1) + 1

    # Branch 2: Regenerate an assistant response (preserving original branch)
    elif payload.regenerate_message_id:
        target_assistant = get_owned_message(db, payload.regenerate_message_id, current_user.id)
        if target_assistant.role != "assistant":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="regenerate_message_id must point to an assistant message.",
            )
        conversation = get_owned_conversation(
            db, target_assistant.conversation_id, current_user.id
        )

        parent_user: Optional[Message] = None
        if target_assistant.parent_message_id:
            parent_user = (
                db.query(Message)
                .filter(
                    Message.id == target_assistant.parent_message_id,
                    Message.conversation_id == conversation.id,
                )
                .first()
            )
        if not parent_user:
            parent_user = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation.id,
                    Message.role == "user",
                    Message.created_at <= target_assistant.created_at,
                    Message.is_active.is_(True),
                )
                .order_by(Message.created_at.desc())
                .first()
            )
        if not parent_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot locate parent user message for regeneration.",
            )

        user_message = get_owned_message(db, parent_user.id, current_user.id)
        attachment_ids = attachment_ids or [att.id for att in user_message.attachments]

        # Preserve prior response(s) while marking them inactive on the active thread
        max_branch = (
            db.query(func.max(Message.branch_index))
            .filter(
                Message.conversation_id == conversation.id,
                Message.parent_message_id == user_message.id,
                Message.role == "assistant",
            )
            .scalar()
        )
        next_branch_index = (max_branch if max_branch is not None else 0) + 1
        db.query(Message).filter(
            Message.conversation_id == conversation.id,
            Message.parent_message_id == user_message.id,
            Message.role == "assistant",
        ).update({"is_active": False})
        db.commit()

    # Branch 3: New user message in existing or newly created conversation
    else:
        if not payload.content or not payload.content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message content is required.",
            )

        if payload.conversation_id:
            conversation = get_owned_conversation(db, payload.conversation_id, current_user.id)
            if conversation.title == "New Conversation":
                existing_count = (
                    db.query(func.count(Message.id))
                    .filter(Message.conversation_id == conversation.id)
                    .scalar()
                    or 0
                )
                if existing_count == 0:
                    conversation.title = _derive_title(payload.content)
        else:
            conversation = Conversation(
                user_id=current_user.id,
                title=_derive_title(payload.content),
            )
            db.add(conversation)
            db.flush()

        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=payload.content.strip(),
            status="completed",
            is_active=True,
        )
        db.add(user_message)
        db.flush()

        if attachment_ids:
            files = (
                db.query(UploadedFile)
                .filter(
                    UploadedFile.user_id == current_user.id,
                    UploadedFile.id.in_(attachment_ids),
                )
                .all()
            )
            for f in files:
                f.conversation_id = conversation.id
                f.message_id = user_message.id
                db.add(f)

        conversation.updated_at = now
        db.add(conversation)
        db.commit()

    # Create streaming assistant placeholder in DB so failures/cancellations persist safely
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content="",
        status="streaming",
        parent_message_id=user_message.id,
        branch_index=next_branch_index,
        is_active=True,
        model_name=settings.NVIDIA_MODEL,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    async def event_generator() -> AsyncIterator[str]:
        accumulated_content: List[str] = []
        accumulated_reasoning: List[str] = []
        prompt_tokens: Optional[int] = None
        completion_tokens: Optional[int] = None
        total_tokens: Optional[int] = None

        try:
            yield _sse_event("status", {"message": "Assembling context & retrieving memories..."})
            assembled = await context_service.assemble_context(
                db=db,
                user=current_user,
                conversation=conversation,
                current_user_message=user_message,
                attachment_ids=attachment_ids,
            )

            yield _sse_event(
                "context",
                {
                    "conversation_id": conversation.id,
                    "user_message_id": user_message.id,
                    "assistant_message_id": assistant_message.id,
                    "estimated_prompt_tokens": assembled.estimated_prompt_tokens,
                    "token_budget": assembled.token_budget,
                    "memories_used": assembled.memories_used,
                    "doc_chunks_used": assembled.doc_chunks_used,
                    "has_summary": assembled.has_summary,
                    "summary_triggered": assembled.summary_triggered,
                    "recent_messages_count": assembled.recent_messages_count,
                    "historical_messages_count": assembled.historical_messages_count,
                },
            )

            yield _sse_event(
                "status",
                {"message": f"Streaming from NVIDIA Nemotron 3 Ultra ({settings.NVIDIA_MODEL})..."},
            )

            async for chunk in llm_service.stream_chat_completion(
                messages=assembled.messages,
                enable_thinking=payload.enable_thinking,
            ):
                if chunk.delta_reasoning:
                    accumulated_reasoning.append(chunk.delta_reasoning)
                    yield _sse_event("reasoning", {"delta": chunk.delta_reasoning})

                if chunk.delta_content:
                    accumulated_content.append(chunk.delta_content)
                    yield _sse_event("delta", {"delta": chunk.delta_content})

                if chunk.prompt_tokens is not None:
                    prompt_tokens = chunk.prompt_tokens
                if chunk.completion_tokens is not None:
                    completion_tokens = chunk.completion_tokens
                if chunk.total_tokens is not None:
                    total_tokens = chunk.total_tokens

            final_text = "".join(accumulated_content)
            final_reasoning = "".join(accumulated_reasoning) or None
            if not final_text.strip():
                raise LLMServiceError(
                    message="NVIDIA Nemotron returned an empty response.",
                    code="empty_response",
                    status_code=502,
                )

            final_prompt_tokens = prompt_tokens or assembled.estimated_prompt_tokens
            final_comp_tokens = completion_tokens or estimate_tokens(final_text)
            final_total_tokens = total_tokens or (final_prompt_tokens + final_comp_tokens)

            assistant_message.content = final_text
            assistant_message.reasoning_content = final_reasoning
            assistant_message.status = "completed"
            assistant_message.prompt_tokens = final_prompt_tokens
            assistant_message.completion_tokens = final_comp_tokens
            assistant_message.total_tokens = final_total_tokens
            assistant_message.updated_at = datetime.now(timezone.utc)
            conversation.updated_at = datetime.now(timezone.utc)
            db.add(assistant_message)
            db.add(conversation)
            db.commit()

            refreshed_user = get_owned_message(db, user_message.id, current_user.id)
            refreshed_assistant = get_owned_message(db, assistant_message.id, current_user.id)
            yield _sse_event(
                "done",
                {
                    "conversation_id": conversation.id,
                    "conversation_title": conversation.title,
                    "user_message": MessageOut.model_validate(refreshed_user).model_dump(mode="json"),
                    "assistant_message": MessageOut.model_validate(refreshed_assistant).model_dump(
                        mode="json"
                    ),
                },
            )

        except asyncio.CancelledError:
            partial = "".join(accumulated_content)
            assistant_message.content = partial
            assistant_message.reasoning_content = "".join(accumulated_reasoning) or None
            assistant_message.status = "cancelled"
            assistant_message.updated_at = datetime.now(timezone.utc)
            db.add(assistant_message)
            db.commit()
            raise

        except LLMServiceError as exc:
            partial = "".join(accumulated_content)
            assistant_message.content = partial
            assistant_message.reasoning_content = "".join(accumulated_reasoning) or None
            assistant_message.status = "error"
            assistant_message.error_message = exc.message
            assistant_message.updated_at = datetime.now(timezone.utc)
            db.add(assistant_message)
            db.commit()

            refreshed_assistant = get_owned_message(db, assistant_message.id, current_user.id)
            yield _sse_event(
                "error",
                {
                    "code": exc.code,
                    "message": exc.message,
                    "assistant_message": MessageOut.model_validate(refreshed_assistant).model_dump(
                        mode="json"
                    ),
                },
            )

        except Exception as exc:
            partial = "".join(accumulated_content)
            assistant_message.content = partial
            assistant_message.status = "error"
            assistant_message.error_message = f"Unexpected streaming error: {exc}"
            assistant_message.updated_at = datetime.now(timezone.utc)
            db.add(assistant_message)
            db.commit()

            refreshed_assistant = get_owned_message(db, assistant_message.id, current_user.id)
            yield _sse_event(
                "error",
                {
                    "code": "internal_error",
                    "message": assistant_message.error_message,
                    "assistant_message": MessageOut.model_validate(refreshed_assistant).model_dump(
                        mode="json"
                    ),
                },
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
