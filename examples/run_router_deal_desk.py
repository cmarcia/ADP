"""Runnable CLI example for Pattern 07: Router (Enterprise SaaS Deal Desk Dispatcher)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.router import (
    DealDeskDispatcher,
    DealDeskDispatchReport,
    build_router_mock_rules,
    build_sample_deal_desk_requests,
)


def format_dispatch_report(report: DealDeskDispatchReport) -> str:
    """Render a DealDeskDispatchReport across all four Router topologies as clean ASCII."""
    divider = "-" * 78
    direct = report.direct_dispatch
    hier = report.hierarchical_dispatch
    ens = report.ensemble_dispatch
    prox = report.proximity_dispatch

    lines: list[str] = [
        divider,
        "1. STANDARD ROUTER: DIRECT DOMAIN TRIAGE (1-to-1 Specialist Dispatch)",
        divider,
        f"Request ID         : {direct.output.request_id}",
        f"Resolved Route     : {direct.resolved_key}",
        f"Route Path         : {' -> '.join(direct.route_path)}",
        f"Confidence         : {direct.decision.confidence:.2f}",
        f"Used Fallback      : {'YES' if direct.used_fallback else 'NO'}",
        f"Selector Rationale : {direct.decision.rationale}",
        f"Specialist Summary : {direct.output.summary}",
        f"Approval Required  : {'YES' if direct.output.approval_required else 'NO'} "
        f"(SLA: {direct.output.sla_hours}h)",
        "Action Items:",
    ]
    for item in direct.output.action_items:
        lines.append(f"  * {item}")

    lines.extend(
        [
            "",
            divider,
            "2. MULTI-LAYERED ROUTER: COARSE-TO-FINE COMPOSITE TREE",
            divider,
            f"Request ID         : {hier.output.request_id}",
            f"Full Route Path    : {' -> '.join(hier.route_path)}",
            f"Leaf Specialist    : {hier.resolved_key}",
            f"Leaf Confidence    : {hier.decision.confidence:.2f}",
            f"Used Fallback      : {'YES' if hier.used_fallback else 'NO'}",
            f"Specialist Summary : {hier.output.summary}",
            f"Approval Required  : {'YES' if hier.output.approval_required else 'NO'} "
            f"(SLA: {hier.output.sla_hours}h)",
            "Action Items:",
        ]
    )
    for item in hier.output.action_items:
        lines.append(f"  * {item}")

    rec = ens.reconciled_output
    lines.extend(
        [
            "",
            divider,
            "3. ENSEMBLE ROUTER: TOP-2 PARALLEL DISPATCH + EXECUTIVE RECONCILIATION",
            divider,
            f"Request ID         : {rec.request_id}",
            f"Ranked Candidates  : {', '.join(ens.decision.ranked_keys)}",
            f"Dispatched (Top-K) : {', '.join(ens.selected_keys)}",
            f"Ranker Rationale   : {ens.decision.rationale}",
            "Parallel Specialist Outputs:",
        ]
    )
    for spec in ens.specialist_results:
        lines.append(
            f"  #{spec.rank} [{spec.route_key}] {spec.output.summary}"
        )
    lines.extend(
        [
            f"Reconciled Summary : {rec.executive_summary}",
            f"Joint Signoff Req. : {'YES' if rec.joint_approval_required else 'NO'}",
            "Conflicts Resolved:",
        ]
    )
    for conflict in rec.conflicts_resolved:
        lines.append(f"  * {conflict}")
    lines.append("Unified Action Plan:")
    for action in rec.unified_action_plan:
        lines.append(f"  * {action}")

    lines.extend(
        [
            "",
            divider,
            "4. PROXIMITY ROUTER: DECENTRALIZED PEER HANDOFF (CYCLE + TTL PROTECTED)",
            divider,
            f"Request ID         : {prox.output.request_id}",
            f"Hop Trace          : {' -> '.join(prox.hop_trace)}",
            f"Handled By         : {prox.handled_by}",
            f"Remaining TTL      : {prox.remaining_ttl}",
            f"Specialist Summary : {prox.output.summary}",
            f"Approval Required  : {'YES' if prox.output.approval_required else 'NO'} "
            f"(SLA: {prox.output.sla_hours}h)",
            "Risk Flags:",
        ]
    )
    for flag in prox.output.risk_flags:
        lines.append(f"  * {flag}")

    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Router Enterprise SaaS Deal Desk demo."""
    parser = argparse.ArgumentParser(
        description=(
            "Run Pattern 07 (Router): Enterprise SaaS RevOps / Deal Desk "
            "Inbound RFP & Procurement Request Dispatcher."
        )
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient mode.",
    )
    return parser.parse_args(argv)


async def run_demo(*, force_mock: bool = False) -> DealDeskDispatchReport:
    """Run DealDeskDispatcher across all four Router topologies and print ASCII output."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_router_mock_rules(),
    )
    mode_label = (
        "MOCK (MockLLMClient)"
        if config.is_mock_mode
        else "LIVE (GeminiLLMClient)"
    )
    divider = "=" * 78
    requests = build_sample_deal_desk_requests()

    try:
        dispatcher = DealDeskDispatcher(
            llm_client=client,
            ensemble_top_k=2,
            proximity_ttl=3,
        )
        report = await dispatcher.run(requests)

        print(divider)
        print("ADP PATTERN 07: ROUTER - ENTERPRISE SAAS REVOPS / DEAL DESK DISPATCHER")
        print(divider)
        print(f"Execution Mode  : {mode_label}")
        print(f"LLM Model       : {config.model_name}")
        print(f"RFP Scenarios   : {len(requests)} concurrent enterprise procurement requests")
        print("")
        print(format_dispatch_report(report))
        print("")
        print(divider)
        print(
            "DEMO COMPLETE: Executed Standard Router, MultiLayeredRouter, "
            "EnsembleRouter, and ProximityRouter concurrently."
        )
        print(divider)
    finally:
        await client.aclose()

    return report


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
