"""End-to-end integration tests for DealDeskDispatcher across all four Router topologies."""

import pytest

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.router import (
    DealDeskDispatcher,
    DealDeskDispatchReport,
    DealDeskDomain,
    build_router_mock_rules,
    build_sample_deal_desk_requests,
)


async def test_deal_desk_dispatcher_executes_all_four_topologies_end_to_end() -> None:
    client = MockLLMClient(rules=build_router_mock_rules())
    dispatcher = DealDeskDispatcher(
        llm_client=client,
        ensemble_top_k=2,
        proximity_ttl=3,
    )
    requests = build_sample_deal_desk_requests()

    report = await dispatcher.run(requests)

    assert isinstance(report, DealDeskDispatchReport)

    # 1. Standard Router: RFP-2026-101 -> security_questionnaire
    direct = report.direct_dispatch
    assert direct.resolved_key == DealDeskDomain.SECURITY_QUESTIONNAIRE.value
    assert direct.route_path == (DealDeskDomain.SECURITY_QUESTIONNAIRE.value,)
    assert direct.used_fallback is False
    assert direct.output.request_id == "RFP-2026-101"
    assert direct.output.domain == DealDeskDomain.SECURITY_QUESTIONNAIRE

    # 2. MultiLayeredRouter: RFP-2026-102 -> commercial -> pricing_desk
    hier = report.hierarchical_dispatch
    assert hier.resolved_key == DealDeskDomain.PRICING_DESK.value
    assert hier.route_path == ("commercial", DealDeskDomain.PRICING_DESK.value)
    assert hier.used_fallback is False
    assert hier.output.request_id == "RFP-2026-102"
    assert hier.output.domain == DealDeskDomain.PRICING_DESK
    assert hier.output.approval_required is True

    # 3. EnsembleRouter: RFP-2026-103 -> Top-2 (pricing_desk, legal_msa) + reconciliation
    ens = report.ensemble_dispatch
    assert ens.selected_keys == (
        DealDeskDomain.PRICING_DESK.value,
        DealDeskDomain.LEGAL_MSA.value,
    )
    assert len(ens.specialist_results) == 2
    assert ens.reconciled_output.request_id == "RFP-2026-103"
    assert ens.reconciled_output.contributing_domains == (
        DealDeskDomain.PRICING_DESK,
        DealDeskDomain.LEGAL_MSA,
    )
    assert ens.reconciled_output.joint_approval_required is True

    # 4. ProximityRouter: RFP-2026-104 -> solutions_architect defers to legal_msa
    prox = report.proximity_dispatch
    assert prox.handled_by == DealDeskDomain.LEGAL_MSA.value
    assert prox.hop_trace == (
        DealDeskDomain.SOLUTIONS_ARCHITECT.value,
        DealDeskDomain.LEGAL_MSA.value,
    )
    assert prox.remaining_ttl == 2
    assert prox.output.request_id == "RFP-2026-104"
    assert prox.output.domain == DealDeskDomain.LEGAL_MSA


async def test_deal_desk_dispatcher_validates_missing_scenario_keys() -> None:
    client = MockLLMClient(rules=build_router_mock_rules())
    dispatcher = DealDeskDispatcher(llm_client=client)

    with pytest.raises(ValueError, match="missing"):
        await dispatcher.run({})
