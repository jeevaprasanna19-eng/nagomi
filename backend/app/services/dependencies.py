"""FastAPI dependency providers for LLM and Context Engineering services."""

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.context_service import ContextEngineeringService
from app.services.llm_service import NemotronLLMService


def get_llm_service(settings: Settings = Depends(get_settings)) -> NemotronLLMService:
    """Provide dedicated NVIDIA Nemotron 3 Ultra LLM service."""
    return NemotronLLMService(settings=settings)


def get_context_service(
    llm_service: NemotronLLMService = Depends(get_llm_service),
    settings: Settings = Depends(get_settings),
) -> ContextEngineeringService:
    """Provide context assembly and token management service."""
    return ContextEngineeringService(llm_service=llm_service, settings=settings)
