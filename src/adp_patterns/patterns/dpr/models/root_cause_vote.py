"""Per-fragment root-cause vote cast by RootCauseVoterElement."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.root_cause_domain import RootCauseDomain
from adp_patterns.patterns.dpr.models.telemetry_modality import TelemetryModality


class RootCauseVote(BaseModel):
    """Structured root-cause classification emitted for a single telemetry fragment."""

    model_config = ConfigDict(frozen=True)

    fragment_id: str = Field(min_length=1)
    modality: TelemetryModality
    domain: RootCauseDomain
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence: str = Field(min_length=1)
