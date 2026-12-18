# NAGOMI Final Testing Report

**Date:** 2026-12-08
**Environment:** Windows, Python 3.14.5 (`backend/.venv`), Node.js v26.14.0, npm 11.21.3

---

## 1. Backend Automated Tests (`pytest`)

Command executed in `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

**Observed Result:** **13 passed in 7.17s** (0 failures, 0 skipped).

| Test Suite | Test Case | Scope & Verification | Status |
| --- | --- | --- | --- |
| `tests/test_auth.py` | `test_register_and_argon2id_hashing` | Account registration, `$argon2id$` hashing verification, zero plaintext storage | PASSED |
| `tests/test_auth.py` | `test_register_duplicate_email_and_validation` | Duplicate email (`409`), weak password (`400`), terms acceptance (`400`) | PASSED |
| `tests/test_auth.py` | `test_login_invalid_password_rate_limit_and_logout` | Wrong password (`401`), sliding-window rate limit (`429` + `Retry-After`), `remember_me`, server session revocation on `/logout` | PASSED |
| `tests/test_auth.py` | `test_protected_endpoints_require_auth` | Unauthenticated requests blocked (`401`) on `/api/auth/me`, `/api/conversations`, `/api/memories`, `/api/settings` | PASSED |
| `tests/test_auth.py` | `test_password_reset_workflow_and_session_invalidation` | Token generation, password reset, prior session revocation, old password rejection | PASSED |
| `tests/test_conversations_and_isolation.py` | `test_conversation_lifecycle_and_search` | Create, list, search (`?search=`), rename, delete (`404` afterward) | PASSED |
| `tests/test_conversations_and_isolation.py` | `test_edit_message_and_regenerate_branching` | SSE streaming, branch regeneration (`branch_index`), branch switching (`/activate`), user message edit superseding downstream active turns, feedback (`up`) | PASSED |
| `tests/test_conversations_and_isolation.py` | `test_user_data_isolation_across_conversations_and_messages` | Cross-user read/rename/delete/edit isolation (`404`) | PASSED |
| `tests/test_context_and_memory.py` | `test_memory_crud_approval_and_user_isolation` | Approved vs unapproved memory filtering, approval via `PATCH`, cross-user isolation | PASSED |
| `tests/test_context_and_memory.py` | `test_context_budget_summarization_and_historical_retrieval` | Token budget cap enforcement, non-destructive summarization (`conversation_summaries`), preservation of original messages, memory & historical keyword retrieval | PASSED |
| `tests/test_ai_and_files.py` | `test_nemotron_streaming_success_and_error_modes` | SSE streaming (`status`, `context`, `reasoning`, `delta`, `done`) with test double (`FakeNemotronLLMService`), plus `missing_api_key`, `invalid_api_key`, `timeout`, `rate_limit`, and `partial_error` error handling without fabricating replies | PASSED |
| `tests/test_ai_and_files.py` | `test_nemotron_service_real_client_config_and_error_mapping` | Unit test verifying `AsyncOpenAI` receives `base_url="https://integrate.api.nvidia.com/v1"`, model `"nvidia/nemotron-3-ultra-550b-a55b"`, and maps `openai.AuthenticationError`, `RateLimitError`, `APITimeoutError` | PASSED |
| `tests/test_ai_and_files.py` | `test_file_upload_extraction_context_injection_and_security` | `.txt`, `.docx`, `.pdf`, `.png` uploads, text extraction & chunking, invalid `.exe` & fake `.pdf` rejection (`400`), user isolation, and `<untrusted_document>` boundary injection | PASSED |

> **Note on mocked AI tests:** All backend AI completion tests used `FakeNemotronLLMService` or mocked `AsyncOpenAI` because `NVIDIA_API_KEY` was not set in the local environment. Live inference against `https://integrate.api.nvidia.com/v1` requires supplying a valid `NVIDIA_API_KEY` in `backend/.env`.

---

## 2. Frontend Automated Tests (`vitest`) & Production Build (`vite`)

Commands executed in `frontend/`:
```powershell
npm test
npm run build
```

**Vitest Observed Result:** **Test Files 2 passed (2), Tests 7 passed (7)** in `5.90s`.
- `src/test/AuthForms.test.tsx` (2 tests): login page official logo (`/assets/nagomi-logo.png`), password visibility toggle, remember-me checkbox, client validation, registration password strength meter, password mismatch check, terms acceptance check.
- `src/test/DashboardAndChat.test.tsx` (5 tests): welcome screen copy and prompt cards, collapsible sidebar & search/new chat/logout controls, safe Markdown rendering stripping `<script>` tags, user edit/assistant regenerate/feedback controls, composer send/stop states, responsive mobile drawer, and memory approval workflow.

**Production Build Observed Result (`tsc -b && vite build`):**
- Built cleanly in `7.64s` (`2130` modules transformed) producing `dist/index.html`, `dist/assets/index--2luqhtP.css`, and `dist/assets/index-DETSyOTT.js`.

---

## 3. Database Migration & Live Runtime Verification

- **Alembic Migration:** `alembic revision --autogenerate -m "initial_schema"` and `alembic upgrade head` succeeded, creating all 10 tables in `backend/data/nagomi.db`.
- **NVIDIA NIM Catalog Check:** Queried `https://integrate.api.nvidia.com/v1/models`, confirming `nvidia/nemotron-3-ultra-550b-a55b` is listed in the live NVIDIA NIM catalog.
- **Live FastAPI Server Smoke Check:** Started Uvicorn on `127.0.0.1:8011` and queried `GET /api/health`:
  - `status`: `"ok"`
  - `database`: `"connected"`
  - `llm_provider`: `"nvidia-nim"`
  - `llm_model`: `"nvidia/nemotron-3-ultra-550b-a55b"`
  - `nvidia_api_configured`: `false`

---

## 4. Pending External User Assets & Credentials

1. **Official Cherry Blossom Logo (`frontend/public/assets/nagomi-logo.png`):** Not found in the workspace during build; the UI references `/assets/nagomi-logo.png` across authentication pages, sidebar, and favicon, with a clean fallback frame until you place your image file there.
2. **NVIDIA NIM API Key (`NVIDIA_API_KEY`):** Not configured in the environment. Add your key from `build.nvidia.com` to `backend/.env` before testing live Nemotron 3 Ultra chat completions.
