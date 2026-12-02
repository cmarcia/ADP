"""Isomorphic telemetry fragment produced by TelemetryDecomposer."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.telemetry_event import TelemetryEvent
from adp_patterns.patterns.dpr.models.telemetry_modality import TelemetryModality


class TelemetryFragment(BaseModel):
    """Bounded modality- and time-windowed slice of an IncidentTelemetryBundle."""

    model_config = ConfigDict(frozen=True)

    fragment_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    modality: TelemetryModality
    window_label: str = Field(min_length=1)
    window_start: datetime
    window_end: datetime
    has_overlap_prefix: bool = False
    events: tuple[TelemetryEvent, ...] = Field(min_length=1)

    def to_text(self) -> str:
        """Render the fragment header and all ordered events as a single text block."""
        header = (
            f"Fragment: {self.fragment_id} | Incident: {self.incident_id} | "
            f"Modality: {self.modality.value} | Window: {self.window_label} | "
            f"OverlapPrefix: {'yes' if self.has_overlap_prefix else 'no'}"
        )
        lines = [header, *(event.to_log_line() for event in self.events)]
        return "\n".join(lines)
