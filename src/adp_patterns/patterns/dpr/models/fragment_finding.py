"""Structured intermediate finding emitted for a single TelemetryFragment."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.telemetry_modality import TelemetryModality


class FragmentFinding(BaseModel):
    """Traceable per-fragment analysis output fed into PostmortemRecomposerElement."""

    model_config = ConfigDict(frozen=True)

    fragment_id: str = Field(min_length=1)
    modality: TelemetryModality
    window_label: str = Field(min_length=1)
    anomalies: tuple[str, ...] = Field(default_factory=tuple)
    timeline_highlights: tuple[str, ...] = Field(default_factory=tuple)
    suspected_services: tuple[str, ...] = Field(default_factory=tuple)
    root_cause_hypothesis: str = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
