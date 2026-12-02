"""Structured action extraction emitted per retrieved SRE runbook."""

from pydantic import BaseModel, ConfigDict, Field


class RunbookActionExtract(BaseModel):
    """Per-runbook extraction produced by RunbookAnalyzerElement."""

    model_config = ConfigDict(frozen=True)

    doc_id: str = Field(min_length=1)
    runbook_title: str = Field(min_length=1)
    matching_symptoms: tuple[str, ...] = Field(default_factory=tuple)
    immediate_mitigations: tuple[str, ...] = Field(default_factory=tuple)
    preventive_actions: tuple[str, ...] = Field(default_factory=tuple)
    rollback_triggers: tuple[str, ...] = Field(default_factory=tuple)
