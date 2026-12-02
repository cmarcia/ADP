"""Structured security and readiness review emitted by PersonaErrand."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.errand.models.risk_level import RiskLevel


class PersonaReview(BaseModel):
    """Output contract for a specialized persona review."""

    model_config = ConfigDict(frozen=True)

    persona: str = Field(min_length=1)
    risk_level: RiskLevel
    findings: tuple[str, ...] = ()
    blocking_issues: tuple[str, ...] = ()
    recommendation: str = Field(min_length=1)
