# NAGOMI — Stateful Conversational AI Platform

**NAGOMI** (*“Your conversations, remembered with intelligence.”*) is a full-stack Stateful Conversational AI Platform built with **React + TypeScript + Tailwind CSS + shadcn/ui**, **FastAPI + SQLAlchemy + Alembic + SQLite**, and **NVIDIA Nemotron 3 Ultra** (`nvidia/nemotron-3-ultra-550b-a55b` via NVIDIA NIM API).

---

## Key Features

- **Authentication & Security**: Argon2id password hashing, JWT + HttpOnly cookie server-tracked sessions (`user_sessions`), remember-me support, login rate limiting, password reset token workflow, and strict per-user data isolation.
- **Persistent Multi-Conversation Management**: Create, rename, search, revisit, edit user messages (non-destructive history with `superseded` branch tracking), regenerate AI responses with branch switching (`< 1/2 >`), feedback controls, and deletion.
- **Context Engineering Engine**:
  - Configurable token budgeting and overflow protection.
  - Recent conversation window + relevance-ranked historical retrieval from older turns.
  - Non-destructive automatic conversation summarization checkpoints (`conversation_summaries`).
- **User-Controlled AI Memory**: Create, search, edit, delete, and explicitly approve memories before they are injected into Nemotron prompts.
- **NVIDIA Nemotron 3 Ultra Streaming**: Real-time Server-Sent Events (SSE) token streaming (`nvidia/nemotron-3-ultra-550b-a55b` at `https://integrate.api.nvidia.com/v1`), optional reasoning trace display, cancellation, token tracking, and resilient error handling with retry (never fabricates responses on failure).
- **Document & Image Uploads**: Drag-and-drop upload for `PDF`, `TXT`, `DOCX`, `PNG`, `JPG`, `JPEG` with magic-byte/signature validation, text extraction, chunking, preview modal, and untrusted-data boundary isolation (`<untrusted_document>`).
- **Official NAGOMI Design System**:
  - Primary Brown: `#593A2B`
  - Secondary Cream: `#F5EBDD`
  - Accent Red Wine: `#722F37`
  - Text Dark Espresso: `#30251F`
  - Surface Warm White: `#FFFCF7`

---

## Official Logo Placement

Place the official NAGOMI cherry blossom tree logo image at:

```text
frontend/public/assets/nagomi-logo.png
```

It is automatically used on the login page, registration page, password reset pages, collapsible sidebar, and browser favicon.

---

## Prerequisites

- **Python** `3.11+` (verified on Python `3.14.5`)
- **Node.js** `20+` and **npm** (verified on Node `v26.14.0`, npm `11.21.3`)
- An **NVIDIA NIM API Key** from [https://build.nvidia.com/](https://build.nvidia.com/)

---

## Installation & Setup

### 1. Configure Backend Environment Variables

Copy `backend/.env.example` to `backend/.env` (if not already present) and fill in your credentials:

```env
JWT_SECRET_KEY=replace-with-a-strong-random-secret
NVIDIA_API_KEY=nvapi-your-actual-key-here
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_MODEL=nvidia/nemotron-3-ultra-550b-a55b
```

> **Security note**: Never commit `.env` files or real API keys to source control.

### 2. Install Backend Dependencies & Initialize SQLite Database

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```

### 3. Configure & Install Frontend Dependencies

```powershell
cd frontend
copy .env.example .env
npm install
```

---

## Running NAGOMI Locally

### Start the FastAPI Backend (Terminal 1)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify backend health at [http://localhost:8000/api/health](http://localhost:8000/api/health) and OpenAPI docs at [http://localhost:8000/docs](http://localhost:8000/docs).

### Start the React Frontend (Terminal 2)

```powershell
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## Creating an Account & Testing AI Chat

1. Navigate to [http://localhost:5173/register](http://localhost:5173/register).
2. Enter your full name, email, and a strong password (minimum 8 characters including uppercase, lowercase, number, and symbol), accept the terms, and click **Create account**.
3. You will be redirected to the protected NAGOMI dashboard (`/chat`).
4. Click an example prompt or enter a question and press **Send**.
5. Responses stream live from **NVIDIA Nemotron 3 Ultra** via SSE.
6. Open **Memories** in the sidebar to approve and manage personal memories, or drag-and-drop a `.pdf`, `.txt`, or `.docx` file into the composer to include document excerpts in context.

---

## Running Automated Tests

### Backend Tests (`pytest`)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & Production Build (`vitest` & `vite`)

```powershell
cd frontend
npm test
npm run build
```

---

## Documentation Index

- [System Architecture & Diagrams](docs/ARCHITECTURE.md)
- [Database Schema & ER Diagram](docs/DATABASE.md)
- [REST & SSE API Reference](docs/API.md)
- [Final Testing Report](docs/TESTING_REPORT.md)

---

## Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| *"NVIDIA API key is not configured on the backend."* | `NVIDIA_API_KEY` is blank in `backend/.env`. | Add your key from `build.nvidia.com` to `backend/.env` and restart Uvicorn. |
| *"NVIDIA NIM rejected the API key."* | Expired or invalid `NVIDIA_API_KEY`. | Regenerate key on `build.nvidia.com` and update `backend/.env`. |
| *"Too many login attempts."* (`429`) | Exceeded `LOGIN_RATE_LIMIT_ATTEMPTS`. | Wait `Retry-After` seconds before retrying. |
| `401 Unauthorized` after server restart or logout | Session expired or revoked. | Sign in again at `/login`. |
| Logo shows placeholder box | Missing logo file at `frontend/public/assets/nagomi-logo.png`. | Save your cherry blossom logo PNG at `frontend/public/assets/nagomi-logo.png`. |
