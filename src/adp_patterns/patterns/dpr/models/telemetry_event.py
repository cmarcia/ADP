"""Immutable timestamped telemetry event model for Cloud SRE incident streams."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.telemetry_modality import TelemetryModality


class TelemetryEvent(BaseModel):
    """A single structured log, metric, Kubernetes event, or distributed trace span."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(min_length=1)
    timestamp: datetime
    modality: TelemetryModality
    service: str = Field(min_length=1)
    severity: str = Field(min_length=1)
    message: str = Field(min_length=1)
    attributes: dict[str, str] = Field(default_factory=dict)

    def to_log_line(self) -> str:
        """Render the event into a compact, deterministic UTC log line."""
        ts = (
            self.timestamp.astimezone(UTC)
            if self.timestamp.tzinfo is not None
            else self.timestamp.replace(tzinfo=UTC)
        )
        attr_text = ""
        if self.attributes:
            pairs = " ".join(f"{k}={v}" for k, v in sorted(self.attributes.items()))
            attr_text = f" [{pairs}]"
        return (
            f"[{ts.strftime('%H:%M:%SZ')}] [{self.severity}] "
            f"[{self.service}] {self.message}{attr_text}"
        )
