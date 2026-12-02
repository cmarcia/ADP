"""Structured response returned by an Enterprise SaaS Deal Desk specialist."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.router.models.deal_desk_domain import DealDeskDomain


class SpecialistResponse(BaseModel):
    """Domain-specific guidance emitted by a single Deal Desk specialist agent."""

    model_config = ConfigDict(frozen=True)

    request_id: str
    domain: DealDeskDomain
    summary: str
    action_items: tuple[str, ...] = ()
    approval_required: bool = False
    sla_hours: int = Field(default=24, ge=1)
    risk_flags: tuple[str, ...] = ()
