"""Unified runbook-grounded remediation plan recomposed from multiple SRE runbooks."""

from pydantic import BaseModel, ConfigDict, Field


class RemediationPlan(BaseModel):
    """Deduplicated immediate mitigation, preventive action, and rollback plan."""

    model_config = ConfigDict(frozen=True)

    summary: str = Field(min_length=1)
    immediate_actions: tuple[str, ...] = Field(min_length=1)
    preventive_actions: tuple[str, ...] = Field(min_length=1)
    rollback_triggers: tuple[str, ...] = Field(min_length=1)
    cited_runbook_ids: tuple[str, ...] = Field(min_length=1)
