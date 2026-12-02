"""Deterministic offline MockRule factory for Pattern 07: Router (Deal Desk)."""

from adp_patterns.core.models import MockRule
from adp_patterns.patterns.router.models import (
    DealDeskDomain,
    RankedRouteDecision,
    ReconciledRFPResponse,
    RouteDecision,
    SpecialistResponse,
)


def build_router_mock_rules() -> tuple[MockRule, ...]:
    """Return deterministic MockRules exercising all four Deal Desk Router topologies."""
    # --- Scenario 1: Direct Router (RFP-2026-101 -> security_questionnaire) ---
    direct_decision = RouteDecision(
        target_key=DealDeskDomain.SECURITY_QUESTIONNAIRE.value,
        confidence=0.97,
        rationale=(
            "Request asks specifically for SOC 2 Type II evidence, EU Frankfurt data "
            "residency attestation, and customer-managed KMS encryption specifications."
        ),
    )
    security_response = SpecialistResponse(
        request_id="RFP-2026-101",
        domain=DealDeskDomain.SECURITY_QUESTIONNAIRE,
        summary=(
            "Approved release of the 2026 SOC 2 Type II bridge letter, EU Frankfurt "
            "(eu-central-1) data residency attestation, and AWS KMS BYOK architecture brief."
        ),
        action_items=(
            "Share NDA-gated SOC 2 Type II report via Trust Center portal.",
            "Attach signed eu-central-1 residency addendum confirming zero cross-region backups.",
            "Provide KMS customer-managed key rotation runbook to Northwind InfoSec.",
        ),
        approval_required=False,
        sla_hours=8,
        risk_flags=(),
    )

    # --- Scenario 2: MultiLayeredRouter (RFP-2026-102 -> commercial -> pricing_desk) ---
    l1_commercial = RouteDecision(
        target_key="commercial",
        confidence=0.96,
        rationale=(
            "Multi-year seat ramp, 22% volume discount, and renewal price cap belong "
            "to the commercial branch."
        ),
    )
    l2_pricing = RouteDecision(
        target_key=DealDeskDomain.PRICING_DESK.value,
        confidence=0.98,
        rationale=(
            "Phased seat ramp and 22% discount require commercial margin-floor and "
            "CPQ pricing desk review."
        ),
    )
    pricing_102_response = SpecialistResponse(
        request_id="RFP-2026-102",
        domain=DealDeskDomain.PRICING_DESK,
        summary=(
            "3-year seat ramp (500 -> 1,500 -> 3,000) with 22% discount clears the 72% "
            "gross-margin floor; 5% renewal cap approved with 36-month non-cancellable term."
        ),
        action_items=(
            "Generate CPQ quote Q-2026-8841 with annual ramp schedule.",
            "Obtain VP Finance counter-signature for discount exceeding 20% tier guardrail.",
            "Include 5% CPI renewal cap rider conditional on 3,000-seat Year 3 commitment.",
        ),
        approval_required=True,
        sla_hours=12,
        risk_flags=("Discount exceeds standard 20% AE threshold by 2 percentage points.",),
    )

    # --- Scenario 3: EnsembleRouter (RFP-2026-103 -> Top-2 pricing_desk + legal_msa) ---
    ranked_103 = RankedRouteDecision(
        ranked_keys=(
            DealDeskDomain.PRICING_DESK.value,
            DealDeskDomain.LEGAL_MSA.value,
            DealDeskDomain.SOLUTIONS_ARCHITECT.value,
        ),
        confidence_scores={
            DealDeskDomain.PRICING_DESK.value: 0.94,
            DealDeskDomain.LEGAL_MSA.value: 0.92,
            DealDeskDomain.SOLUTIONS_ARCHITECT.value: 0.21,
        },
        rationale=(
            "Hybrid $1.2M ARR ask links a 28% volume discount across 4,000 seats with "
            "custom 3x liability cap MSA redlines and bespoke GDPR DPA clauses."
        ),
    )
    pricing_103_response = SpecialistResponse(
        request_id="RFP-2026-103",
        domain=DealDeskDomain.PRICING_DESK,
        summary=(
            "28% discount on 4,000 seats ($1.2M ARR) breaches standard margin floor by 3%; "
            "counter-offer 24% discount with semi-annual true-up or require CFO signoff."
        ),
        action_items=(
            "Model 24% vs 28% net ARR margin impact for CFO Deal Desk committee.",
            "Tie any discount above 24% to multi-year prepayment and standard liability terms.",
        ),
        approval_required=True,
        sla_hours=24,
        risk_flags=("28% discount breaches 25% enterprise margin floor.",),
    )
    legal_103_response = SpecialistResponse(
        request_id="RFP-2026-103",
        domain=DealDeskDomain.LEGAL_MSA,
        summary=(
            "Reject 3x general liability cap; offer 2x super-cap limited strictly to "
            "data breach and GDPR DPA indemnity while keeping general cap at 12 months fees."
        ),
        action_items=(
            "Return redlined MSA Section 11.2 with 12-month general cap and 2x data super-cap.",
            "Incorporate EU Standard Contractual Clauses (SCCs) into GDPR DPA Annex II.",
        ),
        approval_required=True,
        sla_hours=24,
        risk_flags=("3x uncapped general liability exceeds corporate insurance coverage.",),
    )
    reconciled_103 = ReconciledRFPResponse(
        request_id="RFP-2026-103",
        contributing_domains=(
            DealDeskDomain.PRICING_DESK,
            DealDeskDomain.LEGAL_MSA,
        ),
        executive_summary=(
            "Joint Commercial-Legal counter-proposal for Apex Global Logistics ($1.2M ARR): "
            "offer a 24% volume discount (26% max with upfront annual billing) paired with "
            "a 12-month general liability cap and a 2x super-cap scoped to GDPR/data breach."
        ),
        unified_action_plan=(
            "Present unified commercial and legal counter-package to Apex CPO within 24 hours.",
            (
                "Escalate to CFO and General Counsel for joint signoff if Apex insists "
                "on >24% discount."
            ),
            "Attach revised CPQ schedule alongside redlined MSA Section 11.2 and GDPR DPA.",
        ),
        conflicts_resolved=(
            "Linked commercial discount ceiling directly to legal risk exposure so margin "
            "concessions are not granted alongside elevated 3x liability terms.",
        ),
        joint_approval_required=True,
    )

    # --- Scenario 4: ProximityRouter (RFP-2026-104: solutions_architect -> legal_msa) ---
    proximity_sa_defer = RouteDecision(
        target_key=DealDeskDomain.LEGAL_MSA.value,
        confidence=0.95,
        rationale=(
            "Despite the 99.99% API uptime SLA subject line, the core ask demands "
            "uncapped consequential damages and custom MSA indemnification—deferring "
            "to peer node legal_msa."
        ),
    )
    proximity_legal_handle = RouteDecision(
        target_key=DealDeskDomain.LEGAL_MSA.value,
        confidence=0.98,
        rationale=(
            "Consequential damages waiver removal and SLA breach indemnification are "
            "core commercial legal MSA redlines handled locally by legal_msa."
        ),
    )
    legal_104_response = SpecialistResponse(
        request_id="RFP-2026-104",
        domain=DealDeskDomain.LEGAL_MSA,
        summary=(
            "Decline uncapped consequential damages for SLA breaches; offer exclusive "
            "service-credit remedy (up to 25% monthly fee credit) plus termination right "
            "for chronic SLA failure under standard MSA indemnification boundaries."
        ),
        action_items=(
            "Send Meridian General Counsel redlined SLA rider preserving consequential "
            "damages exclusion.",
            "Coordinate with Solutions Architect to confirm 99.99% uptime credit tiers.",
        ),
        approval_required=True,
        sla_hours=16,
        risk_flags=(
            "Uncapped consequential damages violate board-mandated legal fallback policy.",
        ),
    )
    sa_fallback_response = SpecialistResponse(
        request_id="RFP-2026-104",
        domain=DealDeskDomain.SOLUTIONS_ARCHITECT,
        summary="Confirmed multi-AZ active-active topology supporting 99.99% API uptime SLA.",
        action_items=("Share regional failover architecture diagram.",),
        approval_required=False,
        sla_hours=12,
        risk_flags=(),
    )

    return (
        # Scenario 1: Direct Router
        MockRule(
            task_tag="router_direct_selector",
            prompt_contains="RFP-2026-101",
            response_text=direct_decision.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_security",
            prompt_contains="RFP-2026-101",
            response_text=security_response.model_dump_json(),
        ),
        # Scenario 2: MultiLayeredRouter
        MockRule(
            task_tag="router_l1_selector",
            prompt_contains="RFP-2026-102",
            response_text=l1_commercial.model_dump_json(),
        ),
        MockRule(
            task_tag="router_l2_commercial_selector",
            prompt_contains="RFP-2026-102",
            response_text=l2_pricing.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_pricing",
            prompt_contains="RFP-2026-102",
            response_text=pricing_102_response.model_dump_json(),
        ),
        # Scenario 3: EnsembleRouter
        MockRule(
            task_tag="router_ensemble_ranker",
            prompt_contains="RFP-2026-103",
            response_text=ranked_103.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_pricing",
            prompt_contains="RFP-2026-103",
            response_text=pricing_103_response.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_legal",
            prompt_contains="RFP-2026-103",
            response_text=legal_103_response.model_dump_json(),
        ),
        MockRule(
            task_tag="router_ensemble_reconciler",
            prompt_contains="RFP-2026-103",
            response_text=reconciled_103.model_dump_json(),
        ),
        # Scenario 4: ProximityRouter
        MockRule(
            task_tag="router_proximity_solutions_architect",
            prompt_contains="RFP-2026-104",
            response_text=proximity_sa_defer.model_dump_json(),
        ),
        MockRule(
            task_tag="router_proximity_legal_msa",
            prompt_contains="RFP-2026-104",
            response_text=proximity_legal_handle.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_legal",
            prompt_contains="RFP-2026-104",
            response_text=legal_104_response.model_dump_json(),
        ),
        MockRule(
            task_tag="router_specialist_sa",
            response_text=sa_fallback_response.model_dump_json(),
        ),
    )
