"""Runnable CLI example for Pattern 05: Retriever (Global Logistics & Customs Advisory)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.retriever import (
    EmbeddingProvider,
    GeminiEmbedder,
    HashSemanticEmbedder,
    InMemoryVectorStore,
    QdrantVectorStore,
    RetrievalResult,
    ShipmentAdvisoryRequest,
    SupplyChainAdvisoryEngine,
    SupplyChainAdvisoryReport,
    VectorStore,
    build_retriever_mock_rules,
)


def build_demo_requests() -> dict[str, ShipmentAdvisoryRequest]:
    """Construct the three representative logistics shipment advisory requests."""
    return {
        "cold_chain_cif": ShipmentAdvisoryRequest(
            shipment_id="SHP-2026-5010",
            query=(
                "cold-chain pharmaceutical biologics CIF risk transfer, "
                "marine insurance endorsement, and EU customs duty classification"
            ),
            origin_port="USJFK",
            destination_port="NLRTM",
            cargo_description="Temperature-controlled 2C-8C insulin biologics vials",
            incoterms="CIF",
            top_k=3,
        ),
        "exact_code_hazmat": ShipmentAdvisoryRequest(
            shipment_id="SHP-2026-5024",
            query=(
                "UN3480 standalone lithium-ion batteries HS 8507.60 shipping to "
                "Rotterdam NLRTM hazmat segregation and berth congestion"
            ),
            origin_port="CNSHA",
            destination_port="NLRTM",
            cargo_description="Standalone lithium-ion battery modules (UN3480, Class 9)",
            incoterms="CIF",
            top_k=3,
        ),
        "vague_jargon_demurrage": ShipmentAdvisoryRequest(
            shipment_id="SHP-2026-5039",
            query="reefer box rolled at Long Beach - do I owe demurrage?",
            origin_port="KRBUS",
            destination_port="USLGB",
            cargo_description="40ft refrigerated container rolled to next sailing",
            incoterms="FOB",
            top_k=3,
        ),
    }


def _format_retrieval_block(label: str, result: RetrievalResult) -> list[str]:
    lines = [
        f"[{label}]",
        f"  Strategy         : {result.strategy} (reranked={'YES' if result.reranked else 'NO'})",
        f"  Candidates Fetched: {result.candidate_count} -> Returned: {len(result.documents)}",
    ]
    if result.trials_used > 1 or result.relevance_passed is not None:
        status = (
            "PASSED"
            if result.relevance_passed is True
            else "EXHAUSTED"
            if result.relevance_passed is False
            else "N/A"
        )
        lines.append(f"  Active Trials    : {result.trials_used} (relevance={status})")
        for idx, tried in enumerate(result.queries_tried, start=1):
            lines.append(f"    Trial {idx} Query  : {tried}")
    for item in result.documents:
        doc = item.document
        reason = f" | {item.rerank_reason}" if item.rerank_reason else ""
        lines.append(
            f"  #{item.rank} [{doc.doc_id}] ({doc.category.value}) "
            f"score={item.score:.4f} via {item.source} - {doc.title}{reason}"
        )
    return lines


def format_advisory_report(title: str, report: SupplyChainAdvisoryReport) -> str:
    """Render a SupplyChainAdvisoryReport as clean ASCII output."""
    sub_divider = "-" * 78
    advisory = report.advisory
    lines: list[str] = [
        sub_divider,
        title,
        sub_divider,
        f"Shipment ID    : {report.shipment_id}",
        f"Vector Backend : {report.vector_backend}",
        f"Operator Query : {report.query}",
        "",
    ]
    lines.extend(
        _format_retrieval_block("Stage 1: 3-Stage Dense Retriever", report.dense_retrieval)
    )
    lines.append("")
    lines.extend(
        _format_retrieval_block(
            "Stage 2: HybridRetriever (Dense + BM25 + RRF)",
            report.hybrid_retrieval,
        )
    )
    lines.append("")
    lines.extend(
        _format_retrieval_block(
            "Stage 3: ResamplingRetriever (Active Retrieve-Eval-Reformulate)",
            report.resampling_retrieval,
        )
    )
    lines.extend(
        [
            "",
            "[Grounded CustomsAdvisory]",
            f"  HS Code          : {advisory.hs_code}",
            f"  Confidence       : {advisory.confidence:.2f}",
            f"  Cited Doc IDs    : {', '.join(advisory.cited_doc_ids)}",
            f"  Tariff Summary   : {advisory.duty_and_tariff_summary}",
            "  Compliance Notes :",
        ]
    )
    for note in advisory.hazmat_and_compliance_notes:
        lines.append(f"    * {note}")
    lines.append("  Port Disruption Alerts:")
    for alert in advisory.port_disruption_alerts:
        lines.append(f"    * {alert}")
    lines.append("  Recommended Actions:")
    for action in advisory.recommended_actions:
        lines.append(f"    * {action}")
    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Retriever Global Logistics demo."""
    parser = argparse.ArgumentParser(
        description=(
            "Run Pattern 05 (Retriever): Global Logistics Customs HS-Code Classification "
            "& Freight Disruption Advisory."
        )
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient + HashSemanticEmbedder mode.",
    )
    parser.add_argument(
        "--qdrant",
        action="store_true",
        help="Use containerized QdrantVectorStore instead of default InMemoryVectorStore.",
    )
    parser.add_argument(
        "--qdrant-url",
        default="http://localhost:6333",
        help="Base URL of the Qdrant REST server (default: http://localhost:6333).",
    )
    return parser.parse_args(argv)


async def run_demo(
    *,
    force_mock: bool = False,
    use_qdrant: bool = False,
    qdrant_url: str = "http://localhost:6333",
) -> dict[str, SupplyChainAdvisoryReport]:
    """Execute all three logistics retrieval scenarios and print structured reports."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_retriever_mock_rules(),
    )
    embedder: EmbeddingProvider = (
        HashSemanticEmbedder()
        if config.is_mock_mode or not config.gemini_api_key
        else GeminiEmbedder(
            api_key=config.gemini_api_key,
            timeout_seconds=config.timeout_seconds,
        )
    )
    vector_store: VectorStore = (
        QdrantVectorStore(base_url=qdrant_url)
        if use_qdrant
        else InMemoryVectorStore()
    )

    mode_label = (
        "MOCK (MockLLMClient + HashSemanticEmbedder)"
        if config.is_mock_mode
        else "LIVE (GeminiLLMClient + GeminiEmbedder)"
    )
    divider = "=" * 78
    requests = build_demo_requests()
    reports: dict[str, SupplyChainAdvisoryReport] = {}

    try:
        engine = SupplyChainAdvisoryEngine(
            llm_client=client,
            embedder=embedder,
            vector_store=vector_store,
            enable_reranker=True,
            n_max_trials=3,
        )
        indexed_count = await engine.index_corpus()

        print(divider)
        print("ADP PATTERN 05: RETRIEVER - GLOBAL LOGISTICS & CUSTOMS COMPLIANCE ADVISORY")
        print(divider)
        print(f"Execution Mode : {mode_label}")
        print(f"LLM Model      : {config.model_name}")
        print(f"Vector Backend : {engine.vector_backend}")
        print(f"Corpus Indexed : {indexed_count} curated logistics documents")
        print("")

        report_1 = await engine.run(requests["cold_chain_cif"])
        reports[report_1.shipment_id] = report_1
        print(
            format_advisory_report(
                "SCENARIO 1: CONCEPTUAL COLD-CHAIN PHARMA CIF QUERY (DENSE + RERANKER)",
                report_1,
            )
        )
        print("")

        report_2 = await engine.run(requests["exact_code_hazmat"])
        reports[report_2.shipment_id] = report_2
        print(
            format_advisory_report(
                "SCENARIO 2: EXACT-CODE UN3480 / HS 8507.60 / NLRTM (DENSE VS HYBRID RRF)",
                report_2,
            )
        )
        print("")

        report_3 = await engine.run(requests["vague_jargon_demurrage"])
        reports[report_3.shipment_id] = report_3
        print(
            format_advisory_report(
                "SCENARIO 3: VAGUE JARGON SHIPPER QUERY (ACTIVE RESAMPLING RETRIEVER)",
                report_3,
            )
        )
        print("")
        print(divider)
        print(
            f"DEMO COMPLETE: Processed {len(reports)} shipments across Dense, Hybrid, "
            "and Resampling Retriever pipelines."
        )
        print(divider)
    finally:
        await embedder.aclose()
        await client.aclose()

    return reports


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(
        run_demo(
            force_mock=args.mock,
            use_qdrant=args.qdrant,
            qdrant_url=args.qdrant_url,
        )
    )


if __name__ == "__main__":
    main()
