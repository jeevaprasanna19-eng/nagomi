# NAGOMI Database Architecture

NAGOMI uses **SQLite** managed via **SQLAlchemy ORM** and versioned with **Alembic** migrations stored in `backend/migrations/`. On every SQLite connection, `PRAGMA foreign_keys=ON;` and `PRAGMA journal_mode=WAL;` are enforced so cascading deletes and concurrent reads behave reliably.

Persistent database path (configurable via `DATABASE_URL`):
`backend/data/nagomi.db`

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_sessions : owns
    users ||--o{ password_reset_tokens : requests
    users ||--|| user_settings : configures
    users ||--o{ conversations : owns
    users ||--o{ memories : approves
    users ||--o{ uploaded_files : uploads

    conversations ||--o{ messages : contains
    conversations ||--o{ conversation_summaries : checkpoints
    conversations ||--o{ uploaded_files : references
    conversations ||--o{ memories : sources

    messages ||--o{ messages : branches_from
    messages ||--o{ uploaded_files : attaches

    uploaded_files ||--o{ document_chunks : splits_into
```

## Table Specifications

### 1. `users`
- `id` (`VARCHAR(36)`, PK): UUIDv4 user identifier.
- `full_name` (`VARCHAR(120)`, NOT NULL)
- `email` (`VARCHAR(255)`, UNIQUE, INDEX, NOT NULL): Lowercased normalized email.
- `password_hash` (`VARCHAR(255)`, NOT NULL): Argon2id password digest.
- `created_at`, `updated_at` (`DATETIME`, NOT NULL)

### 2. `user_sessions`
- `id` (`VARCHAR(36)`, PK)
- `user_id` (`VARCHAR(36)`, FK -> `users.id` ON DELETE CASCADE, INDEX)
- `token_jti` (`VARCHAR(64)`, UNIQUE, INDEX): Session JWT ID enabling immediate server-side logout/revocation.
- `remember_me` (`BOOLEAN`, NOT NULL)
- `expires_at` (`DATETIME`, NOT NULL)
- `revoked_at` (`DATETIME`, NULLABLE)
- `created_at` (`DATETIME`, NOT NULL)
- Composite index: `ix_user_sessions_user_active (user_id, revoked_at)`

### 3. `password_reset_tokens`
- `id` (`VARCHAR(36)`, PK)
- `user_id` (`VARCHAR(36)`, FK -> `users.id` ON DELETE CASCADE, INDEX)
- `token_hash` (`VARCHAR(128)`, UNIQUE, INDEX): SHA-256 digest of the one-time reset token.
- `expires_at` (`DATETIME`, NOT NULL)
- `used_at` (`DATETIME`, NULLABLE)
- `created_at` (`DATETIME`, NOT NULL)

### 4. `conversations`
- `id` (`VARCHAR(36)`, PK)
- `user_id` (`VARCHAR(36)`, FK -> `users.id` ON DELETE CASCADE, INDEX)
- `title` (`VARCHAR(255)`, NOT NULL)
- `summary` (`TEXT`, NULLABLE): Most recent non-destructive summary of older conversation turns.
- `created_at` (`DATETIME`, NOT NULL)
- `updated_at` (`DATETIME`, INDEX, NOT NULL)

### 5. `messages`
- `id` (`VARCHAR(36)`, PK)
- `conversation_id` (`VARCHAR(36)`, FK -> `conversations.id` ON DELETE CASCADE, INDEX)
- `role` (`VARCHAR(32)`, NOT NULL): `user` | `assistant` | `system`
- `content` (`TEXT`, NOT NULL)
- `status` (`VARCHAR(32)`, NOT NULL): `streaming` | `completed` | `error` | `superseded` | `cancelled`
- `parent_message_id` (`VARCHAR(36)`, FK -> `messages.id` ON DELETE SET NULL, INDEX, NULLABLE): Links assistant response branches to their parent user message.
- `branch_index` (`INTEGER`, NOT NULL, DEFAULT 0): Sibling response branch index.
- `is_active` (`BOOLEAN`, INDEX, NOT NULL, DEFAULT TRUE): Distinguishes active conversation thread from preserved superseded/alternate branches.
- `feedback` (`VARCHAR(16)`, NULLABLE): `up` | `down` | NULL
- `model_name` (`VARCHAR(120)`, NULLABLE): e.g. `nvidia/nemotron-3-ultra-550b-a55b`
- `prompt_tokens`, `completion_tokens`, `total_tokens` (`INTEGER`, NULLABLE)
- `reasoning_content`, `error_message` (`TEXT`, NULLABLE)
- `created_at`, `updated_at` (`DATETIME`, NOT NULL)
- Composite index: `ix_messages_conv_active_created (conversation_id, is_active, created_at)`

### 6. `conversation_summaries`
- `id` (`VARCHAR(36)`, PK)
- `conversation_id` (`VARCHAR(36)`, FK -> `conversations.id` ON DELETE CASCADE, INDEX)
- `summary` (`TEXT`, NOT NULL)
- `covered_until_message_id` (`VARCHAR(36)`, NULLABLE)
- `summarized_message_count` (`INTEGER`, NOT NULL)
- `created_at`, `updated_at` (`DATETIME`, NOT NULL)

### 7. `memories`
- `id` (`VARCHAR(36)`, PK)
- `user_id` (`VARCHAR(36)`, FK -> `users.id` ON DELETE CASCADE, INDEX)
- `memory_content` (`TEXT`, NOT NULL)
- `memory_category` (`VARCHAR(64)`, NOT NULL): `language` | `style` | `project` | `technical` | `instruction` | `general`
- `approved` (`BOOLEAN`, INDEX, NOT NULL): Only `approved=TRUE` memories are injected into prompts.
- `source_conversation_id` (`VARCHAR(36)`, FK -> `conversations.id` ON DELETE SET NULL, NULLABLE)
- `created_at`, `updated_at` (`DATETIME`, NOT NULL)
- Composite index: `ix_memories_user_approved (user_id, approved)`

### 8. `user_settings`
- `id` (`VARCHAR(36)`, PK)
- `user_id` (`VARCHAR(36)`, FK -> `users.id` ON DELETE CASCADE, UNIQUE, INDEX)
- `theme` (`VARCHAR(64)`, NOT NULL, DEFAULT `'nagomi-default'`)
- `preferences` (`JSON`, NOT NULL)
- `created_at`, `updated_at` (`DATETIME`, NOT NULL)

### 9. `uploaded_files` & `document_chunks`
- `uploaded_files`: `id`, `user_id` (FK), `conversation_id` (FK, nullable), `message_id` (FK, nullable), `original_filename`, `stored_filename`, `storage_path`, `content_type`, `file_ext`, `size_bytes`, `extracted_text`, `extraction_status`, `created_at`.
- `document_chunks`: `id`, `file_id` (FK -> `uploaded_files.id` ON DELETE CASCADE, INDEX), `chunk_index`, `content`, `token_count`.
