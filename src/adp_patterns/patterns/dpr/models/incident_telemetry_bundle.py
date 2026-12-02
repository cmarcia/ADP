"""Composite multi-modality telemetry bundle representing an entire outage window."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.telemetry_event import TelemetryEvent


class IncidentTelemetryBundle(BaseModel):
    """Raw incident telemetry export decomposed by TelemetryDecomposer."""

    model_config = ConfigDict(frozen=True)

    incident_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    severity: str = Field(min_length=1)
    started_at: datetime
    resolved_at: datetime
    affected_services: tuple[str, ...] = Field(min_length=1)
    events: tuple[TelemetryEvent, ...] = Field(min_length=1)
