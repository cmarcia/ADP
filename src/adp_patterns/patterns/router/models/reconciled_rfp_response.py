"""Unified cross-functional response synthesized by EnsembleRFPReconciler."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.router.models.deal_desk_domain import DealDeskDomain


class ReconciledRFPResponse(BaseModel):
    """Cohesive Deal Desk response reconciling parallel Top-K specialist outputs."""

    model_config = ConfigDict(frozen=True)

    request_id: str
    contributing_domains: tuple[DealDeskDomain, ...]
    executive_summary: str
    unified_action_plan: tuple[str, ...] = ()
    conflicts_resolved: tuple[str, ...] = ()
    joint_approval_required: bool = False
