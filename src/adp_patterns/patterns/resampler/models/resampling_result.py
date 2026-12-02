"""Successful resampling result carrying the accepted candidate and trial telemetry."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.resampler.models.trial_outcome import TrialOutcome


class ResamplingResult[OutputT](BaseModel):
    """Immutable result emitted when a Resampler finds a passing candidate within budget."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    output: OutputT
    attempts_used: int = Field(ge=1)
    max_trials: int = Field(ge=1)
    trial_outcomes: tuple[TrialOutcome, ...]
