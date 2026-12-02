"""Binary pass/fail verification verdict emitted by ReflectionErrand."""

from pydantic import BaseModel, ConfigDict, Field


class ReflectionVerdict(BaseModel):
    """Structured faithfulness and compliance verification result."""

    model_config = ConfigDict(frozen=True)

    passed: bool
    reasoning: str = Field(min_length=1)
    issues: tuple[str, ...] = ()
