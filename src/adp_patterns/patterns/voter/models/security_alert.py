"""Immutable input model representing a multi-plane SOC security alert."""

from pydantic import BaseModel, ConfigDict


class SecurityAlert(BaseModel):
    """Structured telemetry envelope for a cybersecurity alert under SOC triage."""

    model_config = ConfigDict(frozen=True)

    alert_id: str
    title: str
    timestamp_utc: str
    source_system: str
    affected_asset: str
    network_telemetry: str
    identity_telemetry: str
    cloud_runtime_telemetry: str
    raw_indicators: tuple[str, ...] = ()
