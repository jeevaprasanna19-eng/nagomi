"""Shared pytest fixtures, isolated SQLite DB, and configurable Nemotron test doubles."""

import os
from pathlib import Path
from typing import AsyncIterator, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import rate_limiter
from app.database.session import Base, get_db
from app.main import create_app
from app.services.dependencies import get_context_service, get_llm_service
from app.services.context_service import ContextEngineeringService
from app.services.llm_service import (
    LLMAuthError,
    LLMNotConfiguredError,
    LLMRateLimitError,
    LLMResult,
    LLMServiceError,
    LLMStreamChunk,
    LLMTimeoutError,
    NemotronLLMService,
)


class FakeNemotronLLMService(NemotronLLMService):
    """Deterministic test double for NVIDIA Nemotron 3 Ultra."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings=settings)
        self.mode: str = "ok"
        self.captured_calls: List[List[Dict[str, str]]] = []
        self.reply_chunks: List[str] = ["Hello ", "from ", "Nemotron 3 Ultra!"]
        self.reasoning_chunks: List[str] = []

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        enable_thinking: Optional[bool] = None,
    ) -> LLMResult:
        self.captured_calls.append(messages)
        if self.mode == "missing_key":
            raise LLMNotConfiguredError()
        if self.mode == "invalid_key":
            raise LLMAuthError()
        if self.mode == "timeout":
            raise LLMTimeoutError()
        if self.mode == "rate_limit":
            raise LLMRateLimitError()
        if self.mode == "error":
            raise LLMServiceError("Simulated upstream failure", code="upstream_failure")

        content = "".join(self.reply_chunks)
        return LLMResult(
            content=content,
            reasoning_content="".join(self.reasoning_chunks) or None,
            model=self.settings.NVIDIA_MODEL,
            prompt_tokens=42,
            completion_tokens=12,
            total_tokens=54,
            finish_reason="stop",
        )

    async def stream_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        enable_thinking: Optional[bool] = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        self.captured_calls.append(messages)
        if self.mode == "missing_key":
            raise LLMNotConfiguredError()
        if self.mode == "invalid_key":
            raise LLMAuthError()
        if self.mode == "timeout":
            raise LLMTimeoutError()
        if self.mode == "rate_limit":
            raise LLMRateLimitError()
        if self.mode == "partial_error":
            yield LLMStreamChunk(delta_content="Partial output ")
            raise LLMTimeoutError()
        if self.mode == "empty":
            yield LLMStreamChunk(delta_content="")
            return

        for r in self.reasoning_chunks:
            yield LLMStreamChunk(delta_reasoning=r)
        for chunk in self.reply_chunks:
            yield LLMStreamChunk(delta_content=chunk)
        yield LLMStreamChunk(
            finish_reason="stop",
            prompt_tokens=50,
            completion_tokens=15,
            total_tokens=65,
        )


@pytest.fixture()
def test_env(tmp_path: Path):
    """Create isolated SQLite database and upload dir per test."""
    db_path = tmp_path / "test_nagomi.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    test_settings = Settings(
        APP_ENV="development",
        JWT_SECRET_KEY="test-secret-key-for-nagomi-suite-at-least-32-bytes",
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        UPLOAD_DIR=str(upload_dir),
        MAX_UPLOAD_SIZE_MB=2,
        NVIDIA_API_KEY="nvapi-test-key",
        NVIDIA_MODEL="nvidia/nemotron-3-ultra-550b-a55b",
        LOGIN_RATE_LIMIT_ATTEMPTS=5,
        LOGIN_RATE_LIMIT_WINDOW_SECONDS=60,
        CONTEXT_MAX_TOKENS=2500,
        CONTEXT_RESPONSE_RESERVE_TOKENS=500,
        CONTEXT_RECENT_MESSAGES_LIMIT=4,
        CONTEXT_SUMMARIZE_THRESHOLD_TOKENS=150,
    )

    engine = create_engine(
        test_settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    rate_limiter.clear_all()
    fake_llm = FakeNemotronLLMService(test_settings)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_settings():
        return test_settings

    def override_llm():
        return fake_llm

    def override_context():
        return ContextEngineeringService(llm_service=fake_llm, settings=test_settings)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    app.dependency_overrides[get_llm_service] = override_llm
    app.dependency_overrides[get_context_service] = override_context

    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSessionLocal,
            "settings": test_settings,
            "fake_llm": fake_llm,
            "upload_dir": upload_dir,
        }

    engine.dispose()
    rate_limiter.clear_all()


def register_user(
    client: TestClient,
    email: str = "alice@example.com",
    password: str = "StrongPass!123",
    full_name: str = "Alice Sato",
):
    """Helper to register and return auth response JSON."""
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "accept_terms": True,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def auth_headers(token: str) -> Dict[str, str]:
    """Return Bearer header dict."""
    return {"Authorization": f"Bearer {token}"}
