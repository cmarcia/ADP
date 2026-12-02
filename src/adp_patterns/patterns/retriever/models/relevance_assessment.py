"""Immutable relevance assessment produced by RetrievalRelevanceEvaluator."""

from pydantic import BaseModel, ConfigDict, Field


class RelevanceAssessment(BaseModel):
    """Structured evaluation of whether retrieved documents suffice to answer a query."""

    model_config = ConfigDict(frozen=True)

    is_relevant: bool
    confidence: float = Field(ge=0.0, le=1.0)
    missing_aspects: tuple[str, ...] = Field(default_factory=tuple)
    reasoning: str = Field(min_length=1)
