"""Runnable CLI example for Pattern 06: DPR (Cloud SRE Outage Postmortem Synthesizer)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.dpr import (
    OutagePostmortemEngine,
    OutagePostmortemReport,
    build_dpr_mock_rules,
    build_sample_outage_request,
)
from adp_patterns.patterns.retriever import (
    EmbeddingProvider,
    GeminiEmbedder,
    HashSemanticEmbedder,
)


def format_postmortem_report(report: OutagePostmortemReport) -> str:
    """Render an OutagePostmortemReport across all four DPR pipelines as clean ASCII."""
    divider = "-" * 78
    pm = report.postmortem
    consensus = report.root_cause_consensus
    forensic = report.forensic_retrieval
    plan = report.remediation_plan

    lines: list[str] = [
        divider,
        (
            "1. CORE DPR: EXECUTIVE POSTMORTEM "
            f"(Fragmentation-Concealed | {report.fragment_count} slices)"
        ),
        divider,
        f"Incident ID        : {pm.incident_id}",
        f"Confidence         : {pm.confidence:.2f}",
        f"Affected Services  : {', '.join(pm.affected_services)}",
        f"Executive Summary  : {pm.executive_summary}",
        f"Primary Root Cause : {pm.primary_root_cause}",
        f"Customer Impact    : {pm.customer_impact}",
        f"Resolution Summary : {pm.resolution_summary}",
        "Contributing Factors:",
    ]
    for factor in pm.contributing_factors:
        lines.append(f"  * {factor}")
    lines.append("Unified UTC Timeline:")
    for entry in pm.unified_timeline:
        lines.append(f"  - {entry}")

    lines.extend(
        [
            "",
            divider,
            "2. DECOMPOSE-VOTER: ROOT-CAUSE CONSENSUS (Ch 6 Majority Tally + Shannon Entropy)",
            divider,
            f"Winning Domain     : {consensus.winning_label}",
            f"Total Votes        : {consensus.total_votes}",
            f"Agreement Ratio    : {consensus.agreement_ratio:.2%}",
            f"Unanimous          : {'YES' if consensus.is_unanimous else 'NO'}",
            f"Shannon Entropy    : {consensus.shannon_entropy_bits:.4f} bits "
            f"(normalized={consensus.normalized_entropy:.4f})",
            f"Requires Escalation: {'YES' if consensus.requires_escalation else 'NO'}",
            "Vote Distribution:",
        ]
    )
    for label, count in consensus.vote_counts.items():
        pct = consensus.vote_distribution[label]
        lines.append(f"  * {label}: {count}/{consensus.total_votes} ({pct:.1%})")

    lines.extend(
        [
            "",
            divider,
            "3. DECOMPOSE-RETRIEVER: NEEDLE-IN-A-HAYSTACK FORENSIC QUERY (Ephemeral Hybrid RRF)",
            divider,
            f"Forensic Query     : {forensic.original_query}",
            f"Strategy           : {forensic.strategy} (candidates={forensic.candidate_count}, "
            f"returned={len(forensic.documents)})",
        ]
    )
    for item in forensic.documents:
        doc = item.document
        lines.append(
            f"  #{item.rank} [{doc.doc_id}] score={item.score:.4f} via {item.source} - {doc.title}"
        )
        snippet_lines = doc.content.splitlines()[1:4]
        for snippet in snippet_lines:
            lines.append(f"      {snippet}")

    lines.extend(
        [
            "",
            divider,
            "4. RETRIEVER-PROCESS-RECOMPOSE: RUNBOOK-GROUNDED REMEDIATION PLAN",
            divider,
            f"Cited Runbooks     : {', '.join(plan.cited_runbook_ids)}",
            f"Summary            : {plan.summary}",
            "Immediate Actions:",
        ]
    )
    for action in plan.immediate_actions:
        lines.append(f"  * {action}")
    lines.append("Preventive Actions:")
    for action in plan.preventive_actions:
        lines.append(f"  * {action}")
    lines.append("Automated Rollback Triggers:")
    for trigger in plan.rollback_triggers:
        lines.append(f"  * {trigger}")

    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the DPR Cloud SRE Outage Postmortem demo."""
    parser = argparse.ArgumentParser(
        description=(
            "Run Pattern 06 (Decompose-Process-Recompose / DPR): Cloud SRE Distributed "
            "Microservices Outage Postmortem & Telemetry Synthesizer."
        )
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient + HashSemanticEmbedder mode.",
    )
    return parser.parse_args(argv)


async def run_demo(*, force_mock: bool = False) -> OutagePostmortemReport:
    """Run OutagePostmortemEngine on INC-2026-0418 and print structured ASCII output."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_dpr_mock_rules(),
    )
    embedder: EmbeddingProvider = (
        HashSemanticEmbedder()
        if config.is_mock_mode or not config.gemini_api_key
        else GeminiEmbedder(
            api_key=config.gemini_api_key,
            timeout_seconds=config.timeout_seconds,
        )
    )

    mode_label = (
        "MOCK (MockLLMClient + HashSemanticEmbedder)"
        if config.is_mock_mode
        else "LIVE (GeminiLLMClient + GeminiEmbedder)"
    )
    divider = "=" * 78
    request = build_sample_outage_request()

    try:
        engine = OutagePostmortemEngine(
            llm_client=client,
            embedder=embedder,
            window_minutes=15,
            overlap_minutes=3,
            max_concurrency=6,
        )
        runbook_count = await engine.index_runbooks()
        report = await engine.run(request)

        print(divider)
        print("ADP PATTERN 06: DECOMPOSE-PROCESS-RECOMPOSE (DPR) - CLOUD SRE POSTMORTEM")
        print(divider)
        print(f"Execution Mode  : {mode_label}")
        print(f"LLM Model       : {config.model_name}")
        print(f"Incident        : {request.telemetry_bundle.incident_id} - "
              f"{request.telemetry_bundle.title}")
        print(
            f"Raw Events      : {len(request.telemetry_bundle.events)} events across 4 modalities"
        )
        print(f"Fragments Built : {report.fragment_count} overlapping modality-time slices")
        print(f"Runbooks Indexed: {runbook_count} historical SRE runbooks")
        print("")
        print(format_postmortem_report(report))
        print("")
        print(divider)
        print(
            "DEMO COMPLETE: Executed Core DPR, DecomposeVoter, DecomposeRetriever, "
            "and RetrieverProcessRecompose concurrently."
        )
        print(divider)
    finally:
        await embedder.aclose()
        await client.aclose()

    return report


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
