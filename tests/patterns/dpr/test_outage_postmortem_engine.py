"""End-to-end tests for OutagePostmortemEngine on INC-2026-0418."""

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.dpr import (
    OutagePostmortemEngine,
    RootCauseDomain,
    build_dpr_mock_rules,
    build_sample_outage_request,
)


async def test_outage_postmortem_engine_runs_all_four_dpr_pipelines_end_to_end() -> None:
    request = build_sample_outage_request()
    client = MockLLMClient(rules=build_dpr_mock_rules())

    engine = OutagePostmortemEngine(
        llm_client=client,
        window_minutes=15,
        overlap_minutes=3,
        max_concurrency=6,
    )
    indexed_runbooks = await engine.index_runbooks()
    assert indexed_runbooks == 8

    report = await engine.run(request)

    assert report.incident_id == "INC-2026-0418"
    assert report.fragment_count == 12

    # 1. Core DPR: Executive postmortem with fragmentation concealment.
    pm = report.postmortem
    assert pm.incident_id == "INC-2026-0418"
    assert "9f3c2a1" in pm.primary_root_cause
    assert "pgbouncer" in pm.primary_root_cause.lower()
    assert len(pm.unified_timeline) >= 5
    assert "chunk" not in pm.executive_summary.lower()
    assert "fragment" not in pm.executive_summary.lower()

    # 2. DecomposeVoter: Majority root-cause consensus + Shannon entropy.
    consensus = report.root_cause_consensus
    assert consensus.total_votes == report.fragment_count
    assert consensus.winning_label == RootCauseDomain.DATABASE_CONNECTION_POOL.value
    assert consensus.agreement_ratio == 0.75
    assert consensus.shannon_entropy_bits > 0.0
    assert consensus.requires_escalation is False

    # 3. DecomposeRetriever: Needle-in-a-haystack forensic retrieval.
    forensic = report.forensic_retrieval
    assert forensic.strategy == "hybrid"
    assert len(forensic.documents) == request.forensic_top_k
    joined_forensic_text = "\n".join(doc.document.content for doc in forensic.documents)
    assert "9f3c2a1" in joined_forensic_text
    assert "v4.18.2" in joined_forensic_text
    assert "max_client_conn=500" in joined_forensic_text

    # 4. RetrieverProcessRecompose: Runbook-grounded remediation plan.
    plan = report.remediation_plan
    assert "RB-PG-001" in plan.cited_runbook_ids
    assert len(plan.immediate_actions) >= 2
    assert len(plan.preventive_actions) >= 2
    assert len(plan.rollback_triggers) >= 2

    # Verify all expected LLM task tags were exercised.
    tags = {call.task_tag for call in client.calls}
    assert tags == {
        "dpr_fragment_analysis",
        "dpr_postmortem_recompose",
        "dpr_root_cause_vote",
        "dpr_runbook_analysis",
        "dpr_remediation_recompose",
    }
