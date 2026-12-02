"""Runnable CLI example for Pattern 04: Voter (SOC Multi-Analyst Threat Alert Triage)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.voter import (
    SecurityAlert,
    SOCAlertTriageEngine,
    SOCTriageReport,
    build_voter_mock_rules,
)


def build_demo_alerts() -> dict[str, SecurityAlert]:
    """Construct the two realistic SOC SecurityAlert payloads for the Voter demo."""
    return {
        "high_consensus_critical": SecurityAlert(
            alert_id="ALERT-2026-0891",
            title="Production Billing DB Credential Exfiltration, DNS Beaconing & Rootkit Drop",
            timestamp_utc="2026-11-26T09:14:22Z",
            source_system="SIEM-CloudGuard-EU",
            affected_asset="prod-eu-billing-db-01.internal",
            network_telemetry=(
                "Sustained 30-second DNS TXT beaconing to uncategorized domain "
                "sync-9182.telemetry-edge[.]net accompanied by 4.2 GB encrypted outbound "
                "egress to newly registered ASN 214998 over TCP/443."
            ),
            identity_telemetry=(
                "EC2 instance role prod-billing-db-role queried Instance Metadata Service "
                "v1, exported temporary STS credentials, and executed ListSecrets across "
                "four production payment vaults within 18 seconds."
            ),
            cloud_runtime_telemetry=(
                "eBPF runtime sensor flagged unsigned kernel module kmod_netfilter_ext.ko "
                "loaded into kernel space and a hidden ELF binary executing from /dev/shm."
            ),
            raw_indicators=(
                "dns_txt_beacon:sync-9182.telemetry-edge[.]net",
                "egress_bytes:4509715660",
                "iam_event:SecretsManager:ListSecrets",
                "runtime_event:unsigned_kernel_module:/dev/shm/.kworker",
            ),
        ),
        "ambiguous_split_vote": SecurityAlert(
            alert_id="ALERT-2026-0904",
            title="Off-Hours Service-Account Analytics API Burst From Unlinked NAT IP",
            timestamp_utc="2026-11-26T03:12:08Z",
            source_system="IAM-Anomaly-Detector",
            affected_asset="svc-analytics-reader@prod-data-platform",
            network_telemetry=(
                "Standard TLS 1.3 HTTPS requests to internal read-only reporting API "
                "gateway from a newly provisioned cloud NAT IP; payload sizes match "
                "paginated JSON exports with no DNS tunneling or lateral scanning."
            ),
            identity_telemetry=(
                "Service account svc-analytics-reader issued 14x normal API request volume "
                "at 03:12 UTC with no associated CI/CD deployment ticket or maintenance "
                "window, using a valid short-lived OIDC bearer token."
            ),
            cloud_runtime_telemetry=(
                "Analytics worker pods showed 78% memory utilization during the window; "
                "zero container escapes, zero binary tampering, and zero write operations."
            ),
            raw_indicators=(
                "iam_principal:svc-analytics-reader",
                "api_rate_multiplier:14.2x",
                "http_scope:read_only_reporting",
                "change_ticket:none_found",
            ),
        ),
    }


def format_triage_report(title: str, report: SOCTriageReport) -> str:
    """Render a SOCTriageReport as structured ASCII output."""
    sub_divider = "-" * 78
    majority = report.majority_triage
    committee = report.committee_risk
    divergent = report.divergent_analysis

    vote_tally = ", ".join(
        f"{label.upper()}={count} ({majority.vote_distribution[label]:.0%})"
        for label, count in majority.vote_counts.items()
    )
    routing_status = (
        "ESCALATED TO HUMAN SOC LEAD"
        if report.escalated_to_human_lead
        else "AUTO-CONTAINMENT APPROVED"
    )

    lines: list[str] = [
        sub_divider,
        title,
        sub_divider,
        f"Alert ID       : {report.alert_id}",
        f"Title          : {report.alert_title}",
        f"Final Severity : {report.final_severity.value.upper()}",
        f"Final Action   : {report.final_action.value.upper()}",
        f"Routing Status : {routing_status}",
        "",
        "[Stage 1: Voter - Parallel Majority Vote & Shannon Entropy]",
        f"  Vote Tally          : {vote_tally} (N={majority.total_votes})",
        f"  Winning Label       : {majority.winning_label.upper()}",
        f"  Agreement Ratio     : {majority.agreement_ratio:.2f}",
        f"  Shannon Entropy (H) : {majority.shannon_entropy_bits:.4f} bits",
        f"  Normalized Entropy  : {majority.normalized_entropy:.4f}",
        f"  Entropy Escalation  : {'YES' if majority.requires_escalation else 'NO'}",
        "",
        "[Stage 2: CommitteeVoter - Specialist 0-100 Risk Scoring Panel]",
    ]
    for vote in committee.votes:
        lines.append(
            f"  - {vote.judge_name:<25} ({vote.domain:<18}): "
            f"score={vote.risk_score:>3} | signal={vote.primary_signal}"
        )
    lines.extend(
        [
            (
                f"  Summary Stats       : mean={committee.mean_score:.2f} | "
                f"median={committee.median_score:.1f} | "
                f"min={committee.min_score} | max={committee.max_score} | "
                f"pstdev={committee.std_dev:.2f} | spread={committee.score_spread}"
            ),
            f"  High Disagreement   : {'YES' if committee.high_disagreement else 'NO'}",
            "",
            "[Stage 3: DivergentCommitteeVoter - Non-Reductive Specialist Findings]",
            f"  Specialist Domains  : {', '.join(divergent.specialist_domains)}",
        ]
    )
    for finding in divergent.findings:
        lines.append(f"  - {finding.specialist_name} ({finding.domain}): {finding.summary}")
    lines.append("  Preserved Critical Flags:")
    for flag in divergent.all_critical_flags:
        lines.append(f"    * {flag}")
    lines.append("  Consolidated Actions (Deduplicated):")
    for action in divergent.consolidated_actions:
        lines.append(f"    * {action}")

    if report.escalation_reasons:
        lines.append("")
        lines.append("Escalation Reasons:")
        for reason in report.escalation_reasons:
            lines.append(f"  - {reason}")

    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Voter SOC Alert Triage demo."""
    parser = argparse.ArgumentParser(
        description="Run Pattern 04 (Voter): SOC Multi-Analyst Threat Alert Triage Consensus."
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient mode even if GEMINI_API_KEY is set.",
    )
    return parser.parse_args(argv)


async def run_demo(force_mock: bool = False) -> dict[str, SOCTriageReport]:
    """Execute both SOC alert triage scenarios and print a structured audit report."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_voter_mock_rules(),
    )
    mode_label = "MOCK (Offline Deterministic)" if config.is_mock_mode else "LIVE (Google Gemini)"
    divider = "=" * 78
    alerts = build_demo_alerts()
    reports: dict[str, SOCTriageReport] = {}

    try:
        engine = SOCAlertTriageEngine(
            llm_client=client,
            n_votes=5,
            escalate_entropy_threshold=0.65,
            high_disagreement_spread=20,
        )

        print(divider)
        print("ADP PATTERN 04: VOTER - SOC MULTI-ANALYST THREAT ALERT TRIAGE CONSENSUS")
        print(divider)
        print(f"Execution Mode : {mode_label}")
        print(f"Model          : {config.model_name}")
        print("")

        report_891 = await engine.run(alerts["high_consensus_critical"])
        reports["ALERT-2026-0891"] = report_891
        print(
            format_triage_report(
                "SCENARIO 1: HIGH-CONSENSUS CRITICAL ALERT (AUTO-CONTAINMENT APPROVED)",
                report_891,
            )
        )
        print("")

        report_904 = await engine.run(alerts["ambiguous_split_vote"])
        reports["ALERT-2026-0904"] = report_904
        print(
            format_triage_report(
                "SCENARIO 2: AMBIGUOUS SPLIT-VOTE ALERT (ESCALATED TO HUMAN SOC LEAD)",
                report_904,
            )
        )
        print("")
        print(divider)
        print(f"DEMO COMPLETE: Triaged {len(reports)} SOC alerts across all 3 Voter stages.")
        print(divider)
    finally:
        await client.aclose()

    return reports


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
