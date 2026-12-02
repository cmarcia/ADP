"""Per-trial telemetry record captured during bounded resampling."""

from pydantic import BaseModel, ConfigDict, Field


class TrialOutcome(BaseModel):
    """Immutable audit record for a single sampling trial inside a Resampler."""

    model_config = ConfigDict(frozen=True)

    trial_number: int = Field(ge=1)
    passed: bool
    failed_criteria: tuple[str, ...] = ()
    reason: str = ""
    input_summary: str | None = None
