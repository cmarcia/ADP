"""End-to-end integration tests for SOCAlertTriageEngine across both SOC scenarios."""

import pytest

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.voter import (
    AlertSeverity,
    ContainmentAction,
    SecurityAlert,
    SOCAlertTriageEngine,
    build_voter_mock_rules,
)


def _build_alert_891() -> SecurityAlert:
    return SecurityAlert(
        alert_id="ALERT-2026-0891",
        title="Production Billing DB Credential Exfiltration, DNS Beaconing & Rootkit Drop",
        timestamp_utc="2026-11-26T09:14:22Z",
        source_system="SIEM-CloudGuard-EU",
        affected_asset="prod-eu-billing-db-01.internal",
        network_telemetry="30s DNS TXT beaconing + 4.2 GB egress to uncategorized ASN.",
        identity_telemetry="Instance role exported STS keys and enumerated Secrets Manager.",
        cloud_runtime_telemetry="Unsigned kernel module loaded with /dev/shm reverse shell.",
        raw_indicators=("dns_txt_beacon", "unsigned_kernel_module"),
    )


def _build_alert_904() -> SecurityAlert:
    return SecurityAlert(
        alert_id="ALERT-2026-0904",
        title="Off-Hours Service-Account Analytics API Burst From Unlinked NAT IP",
        timestamp_utc="2026-11-26T03:12:08Z",
        source_system="IAM-Anomaly-Detector",
        affected_asset="svc-analytics-reader@prod-data-platform",
        network_telemetry="Standard TLS 1.3 read-only JSON pagination over HTTPS.",
        identity_telemetry="14x baseline API rate at 03:12 UTC with no change ticket.",
        cloud_runtime_telemetry="Elevated worker memory; zero tampering or write ops.",
        raw_indicators=("api_rate_multiplier:14.2x", "change_ticket:none"),
    )


async def test_soc_triage_engine_approves_auto_containment_on_high_consensus_alert() -> None:
    client = MockLLMClient(rules=build_voter_mock_rules())
    engine = SOCAlertTriageEngine(
        llm_client=client,
        n_votes=5,
        escalate_entropy_threshold=0.65,
        high_disagreement_spread=20,
    )

    report = await engine.run(_build_alert_891())

    assert report.alert_id == "ALERT-2026-0891"
    assert report.final_severity is AlertSeverity.CRITICAL
    assert report.final_action is ContainmentAction.ISOLATE_HOST
    assert report.escalated_to_human_lead is False
    assert report.escalation_reasons == ()

    # Stage 1: 4 CRITICAL, 1 HIGH
    assert report.majority_triage.total_votes == 5
    assert report.majority_triage.agreement_ratio == pytest.approx(0.80)
    assert report.majority_triage.shannon_entropy_bits == pytest.approx(0.7219, abs=1e-4)
    assert report.majority_triage.normalized_entropy == pytest.approx(0.3109, abs=1e-4)
    assert report.majority_triage.requires_escalation is False

    # Stage 2: 94, 89, 92 -> tight committee consensus
    assert report.committee_risk.mean_score == pytest.approx(91.6667, abs=1e-3)
    assert report.committee_risk.median_score == 92.0
    assert report.committee_risk.score_spread == 5
    assert report.committee_risk.high_disagreement is False

    # Stage 3: non-reductive union preserves GDPR/SOC2 compliance flags
    assert any("GDPR" in flag for flag in report.divergent_analysis.all_critical_flags)
    assert any("SOC2" in flag for flag in report.divergent_analysis.all_critical_flags)
    assert len(report.divergent_analysis.specialist_domains) == 3

    # 5 majority votes + 3 committee judges + 3 divergent specialists = 11 LLM calls
    assert len(client.calls) == 11


async def test_soc_triage_engine_escalates_high_entropy_split_vote_alert() -> None:
    client = MockLLMClient(rules=build_voter_mock_rules())
    engine = SOCAlertTriageEngine(
        llm_client=client,
        n_votes=5,
        escalate_entropy_threshold=0.65,
        high_disagreement_spread=20,
    )

    report = await engine.run(_build_alert_904())

    assert report.alert_id == "ALERT-2026-0904"
    assert report.final_severity is AlertSeverity.HIGH
    assert report.final_action is ContainmentAction.ESCALATE_HUMAN
    assert report.escalated_to_human_lead is True
    assert len(report.escalation_reasons) == 2
    assert any("entropy" in reason.lower() for reason in report.escalation_reasons)
    assert any("spread" in reason.lower() for reason in report.escalation_reasons)

    # Stage 1: 2 HIGH, 1 CRITICAL, 1 MEDIUM, 1 LOW
    assert report.majority_triage.total_votes == 5
    assert report.majority_triage.agreement_ratio == pytest.approx(0.40)
    assert report.majority_triage.shannon_entropy_bits == pytest.approx(1.9219, abs=1e-4)
    assert report.majority_triage.normalized_entropy == pytest.approx(0.8277, abs=1e-4)
    assert report.majority_triage.requires_escalation is True

    # Stage 2: 38, 84, 61 -> wide committee disagreement spread
    assert report.committee_risk.mean_score == pytest.approx(61.0)
    assert report.committee_risk.median_score == 61.0
    assert report.committee_risk.score_spread == 46
    assert report.committee_risk.high_disagreement is True

    # Stage 3: preserves all 3 specialist domains for human lead briefing
    assert len(report.divergent_analysis.findings) == 3
    assert len(report.divergent_analysis.all_critical_flags) >= 3
    assert len(client.calls) == 11
