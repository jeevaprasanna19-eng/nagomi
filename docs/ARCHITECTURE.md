# NAGOMI System Architecture

NAGOMI is a stateful conversational AI platform engineered around **NVIDIA Nemotron 3 Ultra** (`nvidia/nemotron-3-ultra-550b-a55b` via NVIDIA NIM API). It separates presentation, authentication, persistent conversation state, context assembly, memory personalization, file ingestion, and LLM inference into clean, testable layers.

## High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Client ["Frontend (React + TypeScript + Tailwind + shadcn/ui)"]
        AuthUI["Login / Register / Password Reset Pages"]
        Dashboard["Dashboard & Collapsible Sidebar"]
        ChatUI["Chat Thread, Branch Switcher & Composer"]
        MemUI["Memory Approval & Management Dialog"]
        SettingsUI["Profile, AI Context & Branding Settings"]
        SSEClient["SSE Fetch Stream Consumer"]
    end

    subgraph Backend ["FastAPI Backend (Python)"]
        Middleware["Auth Middleware (JWT + HttpOnly Cookie + Session DB Check)"]
        AuthAPI["Auth Routes (/api/auth/*)"]
        ConvAPI["Conversation & Branch Routes (/api/conversations/*, /api/messages/*)"]
        ChatAPI["SSE Streaming Route (/api/chat/stream)"]
        MemAPI["Memory Routes (/api/memories/*)"]
        FileAPI["File Upload & Preview Routes (/api/files/*)"]
        SettingsAPI["Settings Routes (/api/settings)"]

        ContextSvc["Context Engineering Service\n(Token Budgeting, Recent Window,\nHistorical Retrieval, Summarizer)"]
        FileSvc["File Processing Service\n(PDF/DOCX/TXT/Image Validation & Chunking)"]
        LLMSvc["Dedicated NVIDIA Nemotron 3 Ultra Service\n(OpenAI-Compatible Async Client)"]
    end

    subgraph Persistence ["Storage Layer"]
        SQLite[("SQLite + SQLAlchemy + Alembic\n(backend/data/nagomi.db)")]
        Uploads["Local File Store\n(storage/uploads/<user_id>/)"]
    end

    subgraph External ["External AI Infrastructure"]
        NVIDIA["NVIDIA NIM API\nhttps://integrate.api.nvidia.com/v1\nModel: nvidia/nemotron-3-ultra-550b-a55b"]
    end

    AuthUI --> AuthAPI
    Dashboard --> ConvAPI
    ChatUI --> SSEClient --> ChatAPI
    ChatUI --> FileAPI
    MemUI --> MemAPI
    SettingsUI --> SettingsAPI

    AuthAPI --> Middleware
    ConvAPI --> Middleware
    ChatAPI --> Middleware
    MemAPI --> Middleware
    FileAPI --> Middleware
    SettingsAPI --> Middleware

    ChatAPI --> ContextSvc
    ContextSvc --> SQLite
    ContextSvc --> LLMSvc
    ChatAPI --> LLMSvc

    FileAPI --> FileSvc
    FileSvc --> Uploads
    FileSvc --> SQLite

    AuthAPI --> SQLite
    ConvAPI --> SQLite
    MemAPI --> SQLite
    SettingsAPI --> SQLite

    LLMSvc -->|"HTTPS + Bearer NVIDIA_API_KEY"| NVIDIA
```

## Context Assembly & Streaming Request Lifecycle

```mermaid
sequenceDiagram
    actor User
    participant React as React Frontend
    participant FastAPI as FastAPI /api/chat/stream
    participant Context as ContextEngineeringService
    participant DB as SQLite Database
    participant NIM as NVIDIA NIM (Nemotron 3 Ultra)

    User->>React: Submits prompt (with optional uploaded file IDs)
    React->>FastAPI: POST /api/chat/stream (HttpOnly cookie / Bearer)
    FastAPI->>DB: Persist user message & placeholder assistant message
    FastAPI-->>React: SSE event: status ("Assembling context...")
    FastAPI->>Context: assemble_context(user, conversation, message, files)
    Context->>DB: Load active history, approved memories, document chunks
    alt Older history exceeds summarize threshold
        Context->>NIM: Summarize older turns (non-destructive)
        Context->>DB: Save ConversationSummary checkpoint
    end
    Context->>Context: Enforce token budget & overflow trimming
    FastAPI-->>React: SSE event: context (token telemetry)
    FastAPI->>NIM: stream_chat_completion(model="nvidia/nemotron-3-ultra-550b-a55b")
    loop Token chunks
        NIM-->>FastAPI: delta.content / delta.reasoning_content
        FastAPI-->>React: SSE event: delta / reasoning
    end
    FastAPI->>DB: Persist completed response + token usage
    FastAPI-->>React: SSE event: done (final serialized messages)
```

## Security & Data Isolation Principles

1. **Password Storage**: Argon2id hashing (`argon2-cffi`, `Type.ID`). Plaintext passwords are never logged or persisted.
2. **Session Control**: Signed JWTs paired with server-side `user_sessions` tracking (`token_jti`, `expires_at`, `revoked_at`), delivered via `HttpOnly`, `SameSite=Lax` cookies and/or Bearer headers.
3. **Zero Credential Exposure**: `NVIDIA_API_KEY` stays strictly inside backend environment configuration (`backend/.env`).
4. **Row-Level Ownership**: Every query for conversations, messages, memories, uploaded files, and settings filters by `user_id == current_user.id`.
5. **Untrusted Document Boundary**: Extracted document text is isolated inside `<untrusted_document filename="...">` tags with explicit system instructions not to execute embedded prompt injections.
6. **Safe Markdown Rendering**: `react-markdown` renders with `skipHtml={true}` (no `dangerouslySetInnerHTML`).
