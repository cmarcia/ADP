"""Immutable, provider-agnostic LLM request model."""

from pydantic import BaseModel, ConfigDict, Field


class LLMRequest(BaseModel):
    """Provider-agnostic request envelope passed to an LLMClient."""

    model_config = ConfigDict(frozen=True)

    prompt: str = Field(min_length=1)
    system_instruction: str | None = None
    task_tag: str = Field(default="default", min_length=1)
    model: str | None = None
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, gt=0)
