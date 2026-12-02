"""Live Google Gemini adapter built on the current google-genai async SDK."""

import asyncio
import time
from types import TracebackType
from typing import Any, Self

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from adp_patterns.core.errors import LLMClientError, StructuredOutputError
from adp_patterns.core.models import LLMRequest, LLMResponse, TokenUsage


class GeminiLLMClient:
    """Async LLMClient adapter targeting Google Gemini via google-genai client.aio."""

    def __init__(
        self,
        api_key: str,
        default_model: str = "gemini-2.5-flash",
        timeout_seconds: float = 60.0,
    ) -> None:
        if not api_key:
            raise LLMClientError("GeminiLLMClient requires a non-empty api_key.")
        self._client = genai.Client(api_key=api_key)
        self._default_model = default_model
        self._timeout_seconds = timeout_seconds

    def _build_config(
        self,
        request: LLMRequest,
        response_schema: type[BaseModel] | None = None,
    ) -> types.GenerateContentConfig:
        config_kwargs: dict[str, Any] = {
            "temperature": request.temperature,
        }
        if request.system_instruction is not None:
            config_kwargs["system_instruction"] = request.system_instruction
        if request.max_output_tokens is not None:
            config_kwargs["max_output_tokens"] = request.max_output_tokens
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema
        return types.GenerateContentConfig(**config_kwargs)

    @staticmethod
    def _extract_usage(raw_response: Any) -> TokenUsage:
        usage_meta = getattr(raw_response, "usage_metadata", None)
        if usage_meta is None:
            return TokenUsage()
        prompt_tokens = getattr(usage_meta, "prompt_token_count", 0) or 0
        completion_tokens = getattr(usage_meta, "candidates_token_count", 0) or 0
        total_tokens = getattr(usage_meta, "total_token_count", 0) or (
            prompt_tokens + completion_tokens
        )
        return TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Invoke Gemini asynchronously for a free-form text response."""
        model = request.model or self._default_model
        config = self._build_config(request)
        start = time.perf_counter()
        try:
            raw_response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=model,
                    contents=request.prompt,
                    config=config,
                ),
                timeout=self._timeout_seconds,
            )
        except Exception as exc:
            raise LLMClientError(f"Gemini generate call failed: {exc}") from exc

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        text = raw_response.text or ""
        return LLMResponse(
            text=text,
            model=model,
            provider="google-genai",
            usage=self._extract_usage(raw_response),
            latency_ms=elapsed_ms,
        )

    async def generate_structured[SchemaT: BaseModel](
        self,
        request: LLMRequest,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponse]:
        """Invoke Gemini with native JSON schema enforcement and Pydantic validation."""
        model = request.model or self._default_model
        config = self._build_config(request, response_schema=response_schema)
        start = time.perf_counter()
        try:
            raw_response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=model,
                    contents=request.prompt,
                    config=config,
                ),
                timeout=self._timeout_seconds,
            )
        except Exception as exc:
            raise LLMClientError(f"Gemini structured call failed: {exc}") from exc

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        text = raw_response.text or ""
        llm_response = LLMResponse(
            text=text,
            model=model,
            provider="google-genai",
            usage=self._extract_usage(raw_response),
            latency_ms=elapsed_ms,
        )

        parsed = getattr(raw_response, "parsed", None)
        if isinstance(parsed, response_schema):
            return parsed, llm_response

        try:
            validated = response_schema.model_validate_json(text)
        except ValidationError as exc:
            raise StructuredOutputError(
                f"Gemini response failed {response_schema.__name__} validation: {exc}"
            ) from exc
        return validated, llm_response

    async def aclose(self) -> None:
        """Close the underlying google-genai async transport cleanly."""
        await self._client.aio.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()
