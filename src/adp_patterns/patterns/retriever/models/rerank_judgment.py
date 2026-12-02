"""Immutable per-document relevance judgment produced by RelevanceReranker."""

from pydantic import BaseModel, ConfigDict, Field


class RerankJudgment(BaseModel):
    """Cross-scored relevance judgment for a single candidate document."""

    model_config = ConfigDict(frozen=True)

    doc_id: str = Field(min_length=1)
    relevance_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1)
