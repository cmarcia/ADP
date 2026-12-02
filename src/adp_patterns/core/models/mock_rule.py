"""Declarative rule model for deterministic MockLLMClient matching."""

from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator


class MockRule(BaseModel):
    """Matches an LLMRequest by task_tag/prompt to return fixed or sequential text."""

    model_config = ConfigDict(frozen=True)

    task_tag: str | None = None
    prompt_contains: str | None = None
    response_text: str | None = None
    responses: tuple[str, ...] | None = None
    cycle_responses: bool = False

    @model_validator(mode="after")
    def _validate_response_source(self) -> Self:
        """Ensure either a fixed response_text or a non-empty responses tuple is configured."""
        if self.responses is not None and len(self.responses) == 0:
            raise ValueError("MockRule.responses must be non-empty when provided.")
        if self.responses is None and self.response_text is None:
            raise ValueError(
                "MockRule requires either response_text or a non-empty responses tuple."
            )
        return self
