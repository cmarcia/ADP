"""Structured policy evaluation verdict returned by guardrail evaluators."""

from pydantic import BaseModel, ConfigDict, Field


class GuardrailEvaluation(BaseModel):
    """Binary compliance verdict produced by an LLM judge or deterministic validator."""

    model_config = ConfigDict(frozen=True)

    passed: bool
    violated_policies: tuple[str, ...] = ()
    internal_reason: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
