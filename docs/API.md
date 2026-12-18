# NAGOMI Backend REST & SSE API Documentation

Base URL (local development): `http://localhost:8000`
Interactive OpenAPI docs when backend is running: `http://localhost:8000/docs`

All protected routes accept either the HttpOnly `nagomi_session` cookie set during login/registration or an `Authorization: Bearer <access_token>` header.

## Health Check
- `GET /api/health` — Returns service health, SQLite connection status, active NVIDIA NIM model (`nvidia/nemotron-3-ultra-550b-a55b`), and whether `NVIDIA_API_KEY` is configured.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register user (`full_name`, `email`, `password`, `confirm_password`, `accept_terms`). Returns `201` with user & session token. Rejects weak passwords (`400`) and duplicate emails (`409`).
- `POST /api/auth/login` — Authenticate (`email`, `password`, `remember_me`). Enforces sliding-window rate limiting (`429` with `Retry-After`).
- `POST /api/auth/logout` — Revokes active database session and clears session cookie.
- `GET /api/auth/me` — Returns current authenticated user profile.
- `POST /api/auth/forgot-password` — Generates one-time SHA-256 hashed password reset token.
- `POST /api/auth/reset-password` — Resets password using token and revokes all prior sessions.
- `PATCH /api/auth/profile` — Updates authenticated user `full_name`.
- `POST /api/auth/change-password` — Updates password after verifying current password.

## Conversations & Messages
- `POST /api/conversations` — Create conversation (`title`).
- `GET /api/conversations?search=...` — List user conversations ordered by `updated_at` descending.
- `GET /api/conversations/{id}` — Retrieve conversation details, active messages, and summary checkpoints.
- `PATCH /api/conversations/{id}` — Rename conversation.
- `DELETE /api/conversations/{id}` — Delete conversation and cascade messages/summaries.
- `POST /api/conversations/{id}/messages` — Create standalone user message.
- `GET /api/conversations/{id}/messages?include_superseded=false` — List ordered conversation messages.
- `PATCH /api/messages/{id}` — Edit user message and mark downstream active messages `superseded`.
- `DELETE /api/messages/{id}` — Delete a message.
- `PATCH /api/messages/{id}/feedback` — Set or clear `up` / `down` feedback on assistant message.
- `POST /api/messages/{id}/activate` — Switch active assistant response branch.
- `POST /api/messages/{id}/regenerate` — Non-streaming regeneration creating a new active branch while preserving prior versions.

## Real-Time AI Streaming (`/api/chat`)
- `POST /api/chat/stream` — Server-Sent Events (`text/event-stream`) endpoint powered by NVIDIA Nemotron 3 Ultra (`nvidia/nemotron-3-ultra-550b-a55b`).
  - Supports new message (`content`, optional `conversation_id`, `attachment_ids`), user message edit (`edit_message_id`, `content`), and assistant regeneration (`regenerate_message_id`).
  - Emitted SSE event types:
    - `status`: `{"message": "..."}`
    - `context`: `{"conversation_id", "estimated_prompt_tokens", "token_budget", "memories_used", "doc_chunks_used", "has_summary", "summary_triggered", ...}`
    - `reasoning`: `{"delta": "..."}` (when thinking trace is enabled)
    - `delta`: `{"delta": "..."}` (streamed assistant tokens)
    - `done`: `{"conversation_id", "conversation_title", "user_message", "assistant_message"}`
    - `error`: `{"code", "message", "assistant_message"}` (if NVIDIA API is unavailable, unconfigured, rate-limited, or times out — never fabricates responses)

## Personal Memories (`/api/memories`)
- `GET /api/memories?search=&approved=&category=` — List user memories.
- `POST /api/memories` — Create memory (`memory_content`, `memory_category`, `approved`).
- `PATCH /api/memories/{id}` — Edit memory or approve/unapprove (`approved: true|false`).
- `DELETE /api/memories/{id}` — Delete memory.
- `POST /api/memories/suggest` — Extract candidate memory items for explicit user review without persisting automatically.

## File Processing (`/api/files`)
- `POST /api/files/upload` — Multipart upload (`PDF`, `TXT`, `DOCX`, `PNG`, `JPG`, `JPEG`). Validates file type/size, extracts document text, chunks into `document_chunks`, and stores file safely under `storage/uploads/<user_id>/`.
- `GET /api/files/{id}` — Retrieve file metadata, chunk count, and extracted text preview.
- `GET /api/files/{id}/content` — Serve original uploaded file to authenticated owner.
- `DELETE /api/files/{id}` — Delete stored file, metadata, and chunks.

## Settings (`/api/settings`)
- `GET /api/settings` — Retrieve user theme (`nagomi-default`) and context/AI preferences.
- `PATCH /api/settings` — Update personalization preferences (`preferred_language`, `response_style`, `context_window_budget`, `recent_messages_limit`, `enable_memory`, `enable_auto_summary`, `enable_thinking`).
