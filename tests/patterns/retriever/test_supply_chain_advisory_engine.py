"""End-to-end tests for SupplyChainAdvisoryEngine across all three Retriever strategies."""

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.retriever import (
    ShipmentAdvisoryRequest,
    SupplyChainAdvisoryEngine,
    build_logistics_corpus,
    build_retriever_mock_rules,
)


async def test_supply_chain_advisory_engine_indexes_and_runs_all_three_scenarios() -> None:
    client = MockLLMClient(rules=build_retriever_mock_rules())
    engine = SupplyChainAdvisoryEngine(llm_client=client, enable_reranker=True, n_max_trials=3)

    corpus = build_logistics_corpus()
    assert len(corpus) == 14
    indexed = await engine.index_corpus()
    assert indexed == 14
    assert engine.vector_backend == "in_memory"

    # Scenario 1: Conceptual cold-chain pharmaceutical CIF query.
    req_1 = ShipmentAdvisoryRequest(
        shipment_id="SHP-2026-5010",
        query="cold-chain pharmaceutical biologics CIF insurance and EU tariff classification",
        origin_port="USJFK",
        destination_port="NLRTM",
        cargo_description="2C-8C insulin biologics",
        incoterms="CIF",
        top_k=3,
    )
    report_1 = await engine.run(req_1)
    assert report_1.dense_retrieval.strategy == "dense"
    assert report_1.dense_retrieval.reranked is True
    assert report_1.hybrid_retrieval.strategy == "hybrid"
    assert report_1.resampling_retrieval.trials_used == 1
    assert report_1.advisory.hs_code == "3004.90"
    retrieved_ids_1 = {d.document.doc_id for d in report_1.resampling_retrieval.documents}
    assert set(report_1.advisory.cited_doc_ids).issubset(retrieved_ids_1)

    # Scenario 2: Exact-code + conceptual query (UN3480 / HS 8507.60 / NLRTM).
    req_2 = ShipmentAdvisoryRequest(
        shipment_id="SHP-2026-5024",
        query="UN3480 standalone lithium-ion batteries HS 8507.60 Rotterdam NLRTM congestion",
        origin_port="CNSHA",
        destination_port="NLRTM",
        cargo_description="Standalone lithium-ion battery packs (UN3480)",
        incoterms="CIF",
        top_k=3,
    )
    report_2 = await engine.run(req_2)
    assert report_2.advisory.hs_code == "8507.60"
    hybrid_ids_2 = {d.document.doc_id for d in report_2.hybrid_retrieval.documents}
    assert {"HAZMAT-UN3480", "TARIFF-8507.60", "PORT-NLRTM-2026"}.issubset(hybrid_ids_2)
    assert set(report_2.advisory.cited_doc_ids).issubset(hybrid_ids_2)

    # Scenario 3: Vague jargon shipper query triggering active resampling reformulation.
    req_3 = ShipmentAdvisoryRequest(
        shipment_id="SHP-2026-5039",
        query="reefer box rolled at Long Beach - do I owe demurrage?",
        origin_port="KRBUS",
        destination_port="USLGB",
        cargo_description="40ft reefer rolled by ocean carrier",
        incoterms="FOB",
        top_k=3,
    )
    report_3 = await engine.run(req_3)
    assert report_3.resampling_retrieval.trials_used == 2
    assert report_3.resampling_retrieval.relevance_passed is True
    assert "USLAX" in report_3.resampling_retrieval.effective_query
    resampling_ids_3 = {d.document.doc_id for d in report_3.resampling_retrieval.documents}
    assert "PORT-USLAX-DEMURRAGE" in resampling_ids_3
    assert "PORT-USLAX-REEFER" in resampling_ids_3
    assert set(report_3.advisory.cited_doc_ids).issubset(resampling_ids_3)
