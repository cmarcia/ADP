"""Immutable token usage telemetry model."""

from pydantic import BaseModel, ConfigDict, Field


class TokenUsage(BaseModel):
    """Tracks token consumption for a single or aggregated LLM call."""

    model_config = ConfigDict(frozen=True)

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
