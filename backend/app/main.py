"""NAGOMI FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import auth, chat, conversations, files, memories, settings as settings_router
from app.core.config import get_settings
from app.database.session import Base, SessionLocal, engine
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure SQLite tables and upload directories exist on startup."""
    cfg = get_settings()
    cfg.resolved_upload_dir
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    """Build and configure FastAPI instance."""
    cfg = get_settings()
    app = FastAPI(
        title="NAGOMI Stateful Conversational AI Platform",
        version="1.0.0",
        description="Backend API for NAGOMI powered by NVIDIA Nemotron 3 Ultra via NVIDIA NIM.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/api/health", tags=["Health"])
    def health_check():
        db_ok = False
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        finally:
            db.close()

        provider = (
            "openrouter"
            if "openrouter.ai" in (cfg.NVIDIA_BASE_URL or "").lower()
            else "nvidia-nim"
        )
        return {
            "status": "ok" if db_ok else "degraded",
            "app": cfg.APP_NAME,
            "database": "connected" if db_ok else "error",
            "llm_provider": provider,
            "llm_model": cfg.NVIDIA_MODEL,
            "nvidia_api_configured": bool((cfg.NVIDIA_API_KEY or "").strip()),
        }

    app.include_router(auth.router)
    app.include_router(conversations.router)
    app.include_router(chat.router)
    app.include_router(memories.router)
    app.include_router(files.router)
    app.include_router(settings_router.router)

    return app


app = create_app()
