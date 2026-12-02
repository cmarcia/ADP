"""Immutable LLM response envelope."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.core.models.token_usage import TokenUsage


class LLMResponse(BaseModel):
    """Provider-agnostic response returned by an LLMClient."""

    model_config = ConfigDict(frozen=True)

    text: str
    model: str
    provider: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    latency_ms: float = Field(default=0.0, ge=0.0)
