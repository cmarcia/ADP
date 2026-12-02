"""Unified, fragmentation-concealed executive postmortem synthesized by Core DPR."""

from pydantic import BaseModel, ConfigDict, Field


class PostmortemSynthesis(BaseModel):
    """Cohesive incident postmortem hiding all underlying telemetry chunking."""

    model_config = ConfigDict(frozen=True)

    incident_id: str = Field(min_length=1)
    executive_summary: str = Field(min_length=1)
    primary_root_cause: str = Field(min_length=1)
    contributing_factors: tuple[str, ...] = Field(min_length=1)
    unified_timeline: tuple[str, ...] = Field(min_length=1)
    affected_services: tuple[str, ...] = Field(min_length=1)
    customer_impact: str = Field(min_length=1)
    resolution_summary: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
