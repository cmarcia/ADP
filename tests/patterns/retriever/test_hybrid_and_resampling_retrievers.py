"""Unit tests for BM25SparseIndex, RRF fusion, HybridRetriever, and ResamplingRetriever."""

import json
import math

import pytest

from adp_patterns.core import MockLLMClient, MockRule
from adp_patterns.patterns.retriever import (
    BM25SparseIndex,
    DocumentCategory,
    HashSemanticEmbedder,
    HybridRetriever,
    InMemoryVectorStore,
    KnowledgeDocument,
    QueryReformulatorElement,
    ResamplingRetriever,
    RetrievalQuery,
    RetrievalRelevanceEvaluator,
    RetrievedDocument,
    build_logistics_corpus,
    reciprocal_rank_fusion,
)


def test_bm25_sparse_index_exact_code_matching() -> None:
    index = BM25SparseIndex()
    corpus = build_logistics_corpus()
    assert index.index_documents(corpus) == len(corpus)

    un3480_hits = index.search("UN3480 8507.60", top_k=3)
    assert un3480_hits
    top_ids = [hit.document.doc_id for hit in un3480_hits[:2]]
    assert "HAZMAT-UN3480" in top_ids
    assert "TARIFF-8507.60" in top_ids
    assert un3480_hits[0].source == "sparse_bm25"

    # Dotted code 8507.20 should rank TARIFF-8507.20 #1 without bleeding into 8507.60.
    lead_acid_hits = index.search("8507.20", top_k=2)
    assert lead_acid_hits[0].document.doc_id == "TARIFF-8507.20"

    # Category filter works on BM25 as well.
    port_hits = index.search(
        "UN3480 NLRTM",
        top_k=3,
        category_filter=DocumentCategory.PORT_ADVISORY,
    )
    assert port_hits[0].document.doc_id == "PORT-NLRTM-2026"


def test_reciprocal_rank_fusion_exact_math_and_tie_breaking() -> None:
    doc_a = KnowledgeDocument(
        doc_id="DOC-A",
        title="Doc A",
        content="Alpha",
        category=DocumentCategory.HAZMAT,
    )
    doc_b = KnowledgeDocument(
        doc_id="DOC-B",
        title="Doc B",
        content="Beta",
        category=DocumentCategory.HAZMAT,
    )
    doc_c = KnowledgeDocument(
        doc_id="DOC-C",
        title="Doc C",
        content="Gamma",
        category=DocumentCategory.HAZMAT,
    )

    dense_list = [
        RetrievedDocument(document=doc_a, score=0.9, source="dense", rank=1),
        RetrievedDocument(document=doc_b, score=0.8, source="dense", rank=2),
    ]
    sparse_list = [
        RetrievedDocument(document=doc_b, score=12.0, source="sparse", rank=1),
        RetrievedDocument(document=doc_c, score=8.0, source="sparse", rank=2),
    ]

    fused = reciprocal_rank_fusion([dense_list, sparse_list], k=60)
    assert [item.document.doc_id for item in fused] == ["DOC-B", "DOC-A", "DOC-C"]
    expected_b = 1.0 / 62 + 1.0 / 61
    expected_a = 1.0 / 61
    expected_c = 1.0 / 62
    assert math.isclose(fused[0].score, expected_b, rel_tol=1e-9)
    assert math.isclose(fused[1].score, expected_a, rel_tol=1e-9)
    assert math.isclose(fused[2].score, expected_c, rel_tol=1e-9)

    with pytest.raises(ValueError, match="positive"):
        reciprocal_rank_fusion([dense_list], k=0)


async def test_hybrid_retriever_parallel_execution_and_rrf_fusion() -> None:
    embedder = HashSemanticEmbedder()
    store = InMemoryVectorStore()
    bm25 = BM25SparseIndex()
    corpus = build_logistics_corpus()

    await store.upsert(
        corpus,
        await embedder.embed_documents([doc.to_index_text() for doc in corpus]),
    )
    bm25.index_documents(corpus)

    hybrid = HybridRetriever(embedder=embedder, vector_store=store, bm25_index=bm25)
    result = await hybrid.run(
        RetrievalQuery(
            query_text="UN3480 HS 8507.60 Rotterdam NLRTM hazmat",
            top_k=3,
            fetch_k=8,
        )
    )
    assert result.strategy == "hybrid"
    assert len(result.documents) == 3
    top_ids = {item.document.doc_id for item in result.documents}
    assert "HAZMAT-UN3480" in top_ids
    assert "TARIFF-8507.60" in top_ids


async def test_resampling_retriever_pass_trial_1_reformulate_trial_2_and_exhaustion() -> None:
    embedder = HashSemanticEmbedder()
    store = InMemoryVectorStore()
    bm25 = BM25SparseIndex()
    corpus = build_logistics_corpus()
    await store.upsert(
        corpus,
        await embedder.embed_documents([doc.to_index_text() for doc in corpus]),
    )
    bm25.index_documents(corpus)
    base_hybrid = HybridRetriever(embedder=embedder, vector_store=store, bm25_index=bm25)

    # Case 1: Passes immediately on Trial 1.
    client_pass_1 = MockLLMClient(
        rules=[
            MockRule(
                task_tag="retriever_relevance_eval",
                response_text=json.dumps(
                    {
                        "is_relevant": True,
                        "confidence": 0.95,
                        "missing_aspects": [],
                        "reasoning": "Exact tariff and hazmat records found on Trial 1.",
                    }
                ),
            )
        ]
    )
    resampler_1 = ResamplingRetriever(
        base_retriever=base_hybrid,
        relevance_evaluator=RetrievalRelevanceEvaluator(client_pass_1),
        query_reformulator=QueryReformulatorElement(client_pass_1),
        n_max_trials=3,
    )
    res_1 = await resampler_1.run(RetrievalQuery(query_text="UN3480 8507.60", top_k=3))
    assert res_1.trials_used == 1
    assert res_1.relevance_passed is True
    assert res_1.queries_tried == ("UN3480 8507.60",)

    # Case 2: Fails Trial 1, reformulates, passes Trial 2.
    client_trial_2 = MockLLMClient(
        rules=[
            MockRule(
                task_tag="retriever_relevance_eval",
                responses=(
                    json.dumps(
                        {
                            "is_relevant": False,
                            "confidence": 0.40,
                            "missing_aspects": ["USLAX demurrage tariff", "FMC OSRA 2022"],
                            "reasoning": "Colloquial jargon lacks port code and tariff terms.",
                        }
                    ),
                    json.dumps(
                        {
                            "is_relevant": True,
                            "confidence": 0.96,
                            "missing_aspects": [],
                            "reasoning": "Reformulated query retrieved USLAX demurrage rules.",
                        }
                    ),
                ),
            ),
            MockRule(
                task_tag="retriever_query_reformulate",
                response_text=json.dumps(
                    {
                        "reformulated_query": "USLAX USLGB demurrage detention FMC OSRA reefer",
                        "rationale": "Add canonical San Pedro Bay port codes and OSRA terms.",
                        "added_terms": ["USLAX", "FMC OSRA"],
                    }
                ),
            ),
        ]
    )
    resampler_2 = ResamplingRetriever(
        base_retriever=base_hybrid,
        relevance_evaluator=RetrievalRelevanceEvaluator(client_trial_2),
        query_reformulator=QueryReformulatorElement(client_trial_2),
        n_max_trials=3,
    )
    res_2 = await resampler_2.run(
        RetrievalQuery(query_text="reefer box rolled at Long Beach - do I owe demurrage?", top_k=3)
    )
    assert res_2.trials_used == 2
    assert res_2.relevance_passed is True
    assert len(res_2.queries_tried) == 2
    assert res_2.effective_query == "USLAX USLGB demurrage detention FMC OSRA reefer"
    assert any(d.document.doc_id == "PORT-USLAX-DEMURRAGE" for d in res_2.documents)

    # Case 3: Exhausts n_max_trials=2 and returns best result with relevance_passed=False.
    client_exhaust = MockLLMClient(
        rules=[
            MockRule(
                task_tag="retriever_relevance_eval",
                responses=(
                    json.dumps(
                        {
                            "is_relevant": False,
                            "confidence": 0.35,
                            "missing_aspects": ["specific tariff code"],
                            "reasoning": "Insufficient evidence on trial 1.",
                        }
                    ),
                    json.dumps(
                        {
                            "is_relevant": False,
                            "confidence": 0.55,
                            "missing_aspects": ["specific tariff code"],
                            "reasoning": "Still insufficient on trial 2.",
                        }
                    ),
                ),
            ),
            MockRule(
                task_tag="retriever_query_reformulate",
                response_text=json.dumps(
                    {
                        "reformulated_query": "USLAX demurrage tariff",
                        "rationale": "Narrow down to USLAX tariff.",
                        "added_terms": ["USLAX"],
                    }
                ),
            ),
        ]
    )
    resampler_3 = ResamplingRetriever(
        base_retriever=base_hybrid,
        relevance_evaluator=RetrievalRelevanceEvaluator(client_exhaust),
        query_reformulator=QueryReformulatorElement(client_exhaust),
        n_max_trials=2,
    )
    res_3 = await resampler_3.run(RetrievalQuery(query_text="ambiguous query", top_k=2))
    assert res_3.trials_used == 2
    assert res_3.relevance_passed is False
    assert len(res_3.queries_tried) == 2
    assert res_3.effective_query == "USLAX demurrage tariff"
