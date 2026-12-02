"""Structural protocol defining the pluggable LLM provider boundary."""

from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from adp_patterns.core.models import LLMRequest, LLMResponse


@runtime_checkable
class LLMClient(Protocol):
    """Port interface implemented by live and mock LLM adapters."""

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a free-form text completion for the given request."""
        ...

    async def generate_structured[SchemaT: BaseModel](
        self,
        request: LLMRequest,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponse]:
        """Generate and validate a Pydantic-typed structured output."""
        ...

    async def aclose(self) -> None:
        """Release any underlying network or transport resources."""
        ...
