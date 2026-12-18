"""Dedicated NVIDIA Nemotron 3 Ultra LLM provider service via NVIDIA NIM API."""

from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional

import openai
from openai import AsyncOpenAI

from app.core.config import Settings, get_settings


class LLMServiceError(Exception):
    """Base error raised by the LLM provider layer."""

    def __init__(self, message: str, code: str = "llm_error", status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class LLMNotConfiguredError(LLMServiceError):
    """Raised when NVIDIA API credentials are not configured."""

    def __init__(self) -> None:
        super().__init__(
            message=(
                "NVIDIA API key is not configured on the backend. "
                "Set NVIDIA_API_KEY in backend/.env to connect to NVIDIA Nemotron 3 Ultra."
            ),
            code="missing_api_key",
            status_code=503,
        )


class LLMAuthError(LLMServiceError):
    """Raised when NVIDIA NIM rejects the configured credentials."""

    def __init__(self, detail: str = "") -> None:
        super().__init__(
            message=f"NVIDIA NIM rejected the API key. Verify NVIDIA_API_KEY. {detail}".strip(),
            code="invalid_api_key",
            status_code=401,
        )


class LLMRateLimitError(LLMServiceError):
    """Raised when NVIDIA NIM rate limits are exceeded."""

    def __init__(self, detail: str = "") -> None:
        super().__init__(
            message=f"NVIDIA Nemotron rate limit reached. Please retry shortly. {detail}".strip(),
            code="rate_limit",
            status_code=429,
        )


class LLMTimeoutError(LLMServiceError):
    """Raised when NVIDIA NIM request times out."""

    def __init__(self) -> None:
        super().__init__(
            message="NVIDIA Nemotron 3 Ultra timed out before completing the response. Please retry.",
            code="timeout",
            status_code=504,
        )


@dataclass
class LLMResult:
    """Completed non-streaming response from Nemotron 3 Ultra."""

    content: str
    reasoning_content: Optional[str]
    model: str
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    total_tokens: Optional[int]
    finish_reason: Optional[str]


@dataclass
class LLMStreamChunk:
    """Single streaming chunk emitted by Nemotron 3 Ultra."""

    delta_content: str = ""
    delta_reasoning: str = ""
    finish_reason: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class NemotronLLMService:
    """Service wrapper around NVIDIA NIM OpenAI-compatible API for Nemotron 3 Ultra."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    @property
    def _is_openrouter(self) -> bool:
        return "openrouter.ai" in (self.settings.NVIDIA_BASE_URL or "").lower()

    def _build_client(self) -> AsyncOpenAI:
        api_key = (self.settings.NVIDIA_API_KEY or "").strip()
        if not api_key:
            raise LLMNotConfiguredError()

        default_headers: Optional[Dict[str, str]] = None
        if self._is_openrouter:
            default_headers = {
                "HTTP-Referer": "http://localhost:5173",
                "X-Title": "NAGOMI",
            }

        return AsyncOpenAI(
            base_url=self.settings.NVIDIA_BASE_URL,
            api_key=api_key,
            timeout=self.settings.NVIDIA_TIMEOUT_SECONDS,
            max_retries=1,
            default_headers=default_headers,
        )

    def _extra_body(self, enable_thinking: Optional[bool]) -> Dict[str, Any]:
        use_thinking = (
            self.settings.NVIDIA_ENABLE_THINKING
            if enable_thinking is None
            else enable_thinking
        )
        if self._is_openrouter:
            return {
                "reasoning": {
                    "enabled": bool(use_thinking),
                }
            }
        return {
            "chat_template_kwargs": {
                "enable_thinking": bool(use_thinking),
            }
        }

    def _map_openai_error(self, exc: Exception) -> LLMServiceError:
        if isinstance(exc, LLMServiceError):
            return exc
        if isinstance(exc, openai.AuthenticationError):
            return LLMAuthError()
        if isinstance(exc, openai.RateLimitError):
            return LLMRateLimitError()
        if isinstance(exc, openai.APITimeoutError):
            return LLMTimeoutError()
        if isinstance(exc, openai.APIConnectionError):
            return LLMServiceError(
                message="Unable to reach NVIDIA NIM API endpoint. Check network connectivity.",
                code="connection_error",
                status_code=503,
            )
        if isinstance(exc, openai.APIStatusError):
            return LLMServiceError(
                message=f"NVIDIA NIM returned status {exc.status_code}. Please retry.",
                code="provider_status_error",
                status_code=502,
            )
        return LLMServiceError(
            message=f"Unexpected error communicating with NVIDIA Nemotron 3 Ultra: {exc}",
            code="unexpected_llm_error",
            status_code=502,
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        enable_thinking: Optional[bool] = None,
    ) -> LLMResult:
        """Execute a standard non-streaming completion against NVIDIA Nemotron 3 Ultra."""
        client = self._build_client()
        try:
            response = await client.chat.completions.create(
                model=self.settings.NVIDIA_MODEL,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.settings.NVIDIA_TEMPERATURE if temperature is None else temperature,
                top_p=self.settings.NVIDIA_TOP_P,
                max_tokens=self.settings.NVIDIA_MAX_TOKENS if max_tokens is None else max_tokens,
                stream=False,
                extra_body=self._extra_body(enable_thinking),
            )
        except Exception as exc:
            raise self._map_openai_error(exc) from exc

        if not response.choices:
            raise LLMServiceError(
                message="NVIDIA Nemotron returned an empty response.",
                code="empty_response",
                status_code=502,
            )

        choice = response.choices[0]
        content = choice.message.content or ""
        reasoning = getattr(choice.message, "reasoning_content", None) or getattr(
            choice.message, "reasoning", None
        )
        usage = response.usage
        return LLMResult(
            content=content,
            reasoning_content=reasoning,
            model=response.model or self.settings.NVIDIA_MODEL,
            prompt_tokens=usage.prompt_tokens if usage else None,
            completion_tokens=usage.completion_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
            finish_reason=choice.finish_reason,
        )

    async def stream_chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        enable_thinking: Optional[bool] = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Stream real-time completion tokens from NVIDIA Nemotron 3 Ultra."""
        client = self._build_client()
        kwargs: Dict[str, Any] = {
            "model": self.settings.NVIDIA_MODEL,
            "messages": messages,
            "temperature": self.settings.NVIDIA_TEMPERATURE if temperature is None else temperature,
            "top_p": self.settings.NVIDIA_TOP_P,
            "max_tokens": self.settings.NVIDIA_MAX_TOKENS if max_tokens is None else max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            "extra_body": self._extra_body(enable_thinking),
        }

        try:
            stream = await client.chat.completions.create(**kwargs)
        except openai.BadRequestError:
            # Fallback if endpoint rejects stream_options
            kwargs.pop("stream_options", None)
            try:
                stream = await client.chat.completions.create(**kwargs)
            except Exception as exc:
                raise self._map_openai_error(exc) from exc
        except Exception as exc:
            raise self._map_openai_error(exc) from exc

        try:
            async for chunk in stream:
                usage = getattr(chunk, "usage", None)
                prompt_toks = usage.prompt_tokens if usage else None
                comp_toks = usage.completion_tokens if usage else None
                tot_toks = usage.total_tokens if usage else None

                if not getattr(chunk, "choices", None):
                    if usage:
                        yield LLMStreamChunk(
                            prompt_tokens=prompt_toks,
                            completion_tokens=comp_toks,
                            total_tokens=tot_toks,
                        )
                    continue

                choice = chunk.choices[0]
                delta = choice.delta
                delta_content = getattr(delta, "content", None) or ""
                delta_reasoning = (
                    getattr(delta, "reasoning_content", None)
                    or getattr(delta, "reasoning", None)
                    or ""
                )
                yield LLMStreamChunk(
                    delta_content=delta_content,
                    delta_reasoning=delta_reasoning,
                    finish_reason=choice.finish_reason,
                    prompt_tokens=prompt_toks,
                    completion_tokens=comp_toks,
                    total_tokens=tot_toks,
                )
        except Exception as exc:
            raise self._map_openai_error(exc) from exc
