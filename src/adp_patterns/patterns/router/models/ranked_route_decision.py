"""Ranked multi-target routing decision for Top-K ensemble dispatch."""

from pydantic import BaseModel, ConfigDict, Field


class RankedRouteDecision(BaseModel):
    """Structured ranked candidate list emitted by an ensemble router selector."""

    model_config = ConfigDict(frozen=True)

    ranked_keys: tuple[str, ...] = Field(min_length=1)
    confidence_scores: dict[str, float] = Field(default_factory=dict)
    rationale: str
