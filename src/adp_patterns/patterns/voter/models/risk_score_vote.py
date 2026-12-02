"""Numeric risk-score vote emitted by a specialist committee judge."""

from pydantic import BaseModel, ConfigDict, Field


class RiskScoreVote(BaseModel):
    """Structured 0-100 risk assessment from a single domain judge."""

    model_config = ConfigDict(frozen=True)

    judge_name: str
    domain: str
    risk_score: int = Field(ge=0, le=100)
    confidence_notes: str
    primary_signal: str
