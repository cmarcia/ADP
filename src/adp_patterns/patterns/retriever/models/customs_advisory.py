"""Immutable grounded customs and freight disruption advisory model."""

from pydantic import BaseModel, ConfigDict, Field


class CustomsAdvisory(BaseModel):
    """Structured, citation-grounded advisory synthesized from retrieved evidence."""

    model_config = ConfigDict(frozen=True)

    hs_code: str = Field(min_length=1)
    duty_and_tariff_summary: str = Field(min_length=1)
    hazmat_and_compliance_notes: tuple[str, ...] = Field(default_factory=tuple)
    port_disruption_alerts: tuple[str, ...] = Field(default_factory=tuple)
    recommended_actions: tuple[str, ...] = Field(default_factory=tuple)
    cited_doc_ids: tuple[str, ...] = Field(default_factory=tuple)
    confidence: float = Field(ge=0.0, le=1.0)
