"""Deterministic offline LLMClient adapter for zero-cost demos and tests."""

import asyncio
import time
from collections.abc import Sequence
from types import TracebackType
from typing import Self

from pydantic import BaseModel, ValidationError

from adp_patterns.core.errors import LLMClientError, StructuredOutputError
from adp_patterns.core.models import LLMRequest, LLMResponse, MockRule, TokenUsage


class MockLLMClient:
    """Rule-based async LLMClient that validates structured outputs with Pydantic v2."""

    def __init__(
        self,
        rules: Sequence[MockRule] = (),
        *,
        default_model: str = "mock-gemini-2.5-flash",
        default_response: str | None = None,
        simulated_latency_ms: float = 0.0,
    ) -> None:
        self._rules: tuple[MockRule, ...] = tuple(rules)
        self._default_model = default_model
        self._default_response = default_response
        self._simulated_latency_ms = simulated_latency_ms
        self._rule_hit_counts: dict[int, int] = {}
        self.calls: list[LLMRequest] = []

    def _match_rule(self, request: LLMRequest) -> str:
        for index, rule in enumerate(self._rules):
            tag_matches = rule.task_tag is None or rule.task_tag == request.task_tag
            prompt_matches = (
                rule.prompt_contains is None or rule.prompt_contains in request.prompt
            )
            if tag_matches and prompt_matches:
                hit_index = self._rule_hit_counts.get(index, 0)
                self._rule_hit_counts[index] = hit_index + 1
                if rule.responses is not None:
                    if rule.cycle_responses:
                        return rule.responses[hit_index % len(rule.responses)]
                    clamped_index = min(hit_index, len(rule.responses) - 1)
                    return rule.responses[clamped_index]
                if rule.response_text is not None:
                    return rule.response_text

        if self._default_response is not None:
            return self._default_response

        raise LLMClientError(
            f"No MockRule matched request with task_tag={request.task_tag!r}."
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Return a deterministic mock completion and record the request."""
        start = time.perf_counter()
        if self._simulated_latency_ms > 0.0:
            await asyncio.sleep(self._simulated_latency_ms / 1000.0)

        self.calls.append(request)
        text = self._match_rule(request)

        prompt_tokens = max(1, len(request.prompt.split()))
        completion_tokens = max(1, len(text.split()))
        usage = TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        return LLMResponse(
            text=text,
            model=request.model or self._default_model,
            provider="mock",
            usage=usage,
            latency_ms=elapsed_ms,
        )

    async def generate_structured[SchemaT: BaseModel](
        self,
        request: LLMRequest,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponse]:
        """Return a deterministic response validated against response_schema."""
        response = await self.generate(request)
        try:
            parsed = response_schema.model_validate_json(response.text)
        except ValidationError as exc:
            raise StructuredOutputError(
                f"Mock response for task_tag={request.task_tag!r} failed "
                f"{response_schema.__name__} validation: {exc}"
            ) from exc
        return parsed, response

    async def aclose(self) -> None:
        """No-op shutdown for protocol compatibility."""

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()
