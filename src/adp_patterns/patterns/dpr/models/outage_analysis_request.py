"""Composite request envelope accepted by OutagePostmortemEngine."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.incident_telemetry_bundle import (
    IncidentTelemetryBundle,
)


class OutageAnalysisRequest(BaseModel):
    """Combines raw incident telemetry with forensic and runbook-remediation queries."""

    model_config = ConfigDict(frozen=True)

    telemetry_bundle: IncidentTelemetryBundle
    forensic_query: str = Field(min_length=1)
    remediation_query: str = Field(min_length=1)
    forensic_top_k: int = Field(default=3, ge=1, le=10)
    runbook_top_k: int = Field(default=3, ge=1, le=10)
