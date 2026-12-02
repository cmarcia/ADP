"""Unit tests for core Retriever components: embedder, cosine, stores, and 3-stage Retriever."""

import json
import math
from typing import Any

import pytest

from adp_patterns.core import MockLLMClient, MockRule
from adp_patterns.core.errors import ADPError
from adp_patterns.patterns.retriever import (
    DocumentCategory,
    HashSemanticEmbedder,
    InMemoryVectorStore,
    KnowledgeDocument,
    QdrantVectorStore,
    RelevanceReranker,
    RetrievalQuery,
    Retriever,
    build_logistics_corpus,
    cosine_similarity,
)


async def test_hash_semantic_embedder_determinism_and_unit_norm() -> None:
    embedder = HashSemanticEmbedder(dimensions=128)
    assert embedder.dimensions == 128

    vec_1 = await embedder.embed_query("cold-chain pharmaceutical biologics CIF")
    vec_2 = await embedder.embed_query("cold-chain pharmaceutical biologics CIF")
    assert vec_1 == vec_2
    assert len(vec_1) == 128
    assert math.isclose(math.sqrt(sum(v * v for v in vec_1)), 1.0, rel_tol=1e-6)

    related = await embedder.embed_query("refrigerated insulin temperature excursion")
    unrelated = await embedder.embed_query("lead-acid UPS stationary backup storage")
    assert cosine_similarity(vec_1, related) > cosine_similarity(vec_1, unrelated)


def test_cosine_similarity_math_and_validation() -> None:
    assert math.isclose(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)
    assert math.isclose(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)
    assert math.isclose(cosine_similarity([1.0, 0.0], [-1.0, 0.0]), -1.0)
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0

    with pytest.raises(ValueError, match="Vector dimension mismatch"):
        cosine_similarity([1.0, 0.0], [1.0, 0.0, 0.0])


async def test_in_memory_vector_store_upsert_search_and_filters() -> None:
    embedder = HashSemanticEmbedder()
    store = InMemoryVectorStore()
    corpus = build_logistics_corpus()
    embeddings = await embedder.embed_documents([doc.to_index_text() for doc in corpus])

    count = await store.upsert(corpus, embeddings)
    assert count == len(corpus)
    assert store.document_count == len(corpus)
    assert store.backend_name == "in_memory"

    query_vec = await embedder.embed_query("lithium-ion battery tariff duty")
    hazmat_only = await store.search(
        query_vec,
        top_k=5,
        category_filter=DocumentCategory.HAZMAT,
    )
    assert hazmat_only
    assert all(hit.document.category == DocumentCategory.HAZMAT for hit in hazmat_only)

    us_only = await store.search(
        query_vec,
        top_k=5,
        metadata_filters={"region": "US"},
    )
    assert us_only
    assert all(hit.document.metadata.get("region") == "US" for hit in us_only)


async def test_qdrant_vector_store_offline_mock_transport() -> None:
    recorded_calls: list[tuple[str, str, dict[str, Any] | None]] = []
    collection_exists = False

    def fake_transport(
        method: str,
        path: str,
        payload: dict[str, Any] | None,
    ) -> tuple[int, dict[str, Any]]:
        nonlocal collection_exists
        recorded_calls.append((method, path, payload))
        if method == "GET" and path == "/collections/test_col":
            return (200, {"status": "ok"}) if collection_exists else (404, {"status": "not found"})
        if method == "PUT" and path == "/collections/test_col":
            collection_exists = True
            return 200, {"result": True}
        if method == "PUT" and path == "/collections/test_col/points?wait=true":
            return 200, {"result": {"status": "completed"}}
        if method == "POST" and path == "/collections/test_col/points/query":
            return 200, {
                "result": {
                    "points": [
                        {
                            "id": "mock-id",
                            "score": 0.91,
                            "payload": {
                                "doc_id": "HAZMAT-UN3480",
                                "title": "UN3480 Standalone Lithium-Ion",
                                "content": "Class 9 IATA PI 965.",
                                "category": "hazmat",
                                "metadata": {"un_number": "UN3480"},
                            },
                        }
                    ]
                }
            }
        return 500, {"error": "unexpected"}

    store = QdrantVectorStore(
        base_url="http://localhost:6333",
        collection_name="test_col",
        transport=fake_transport,
    )
    doc = KnowledgeDocument(
        doc_id="HAZMAT-UN3480",
        title="UN3480 Standalone Lithium-Ion",
        content="Class 9 IATA PI 965.",
        category=DocumentCategory.HAZMAT,
        metadata={"un_number": "UN3480"},
    )
    upserted = await store.upsert([doc], [[0.5, 0.5, 0.5, 0.5]])
    assert upserted == 1
    assert recorded_calls[0][0] == "GET"
    assert recorded_calls[1][0] == "PUT"
    assert recorded_calls[1][2] == {"vectors": {"size": 4, "distance": "Cosine"}}

    upsert_points = recorded_calls[2][2]["points"]  # type: ignore[index]
    assert len(upsert_points) == 1
    assert upsert_points[0]["payload"]["doc_id"] == "HAZMAT-UN3480"

    hits = await store.search(
        [0.5, 0.5, 0.5, 0.5],
        top_k=3,
        category_filter=DocumentCategory.HAZMAT,
        metadata_filters={"un_number": "UN3480"},
    )
    assert len(hits) == 1
    assert hits[0].document.doc_id == "HAZMAT-UN3480"
    assert hits[0].source == "dense_qdrant"
    query_payload = recorded_calls[3][2]
    assert query_payload is not None
    assert query_payload["filter"] == {
        "must": [
            {"key": "category", "match": {"value": "hazmat"}},
            {"key": "metadata.un_number", "match": {"value": "UN3480"}},
        ]
    }


async def test_qdrant_vector_store_raises_adp_error_on_http_failure() -> None:
    def failing_transport(
        method: str,
        path: str,
        payload: dict[str, Any] | None,
    ) -> tuple[int, dict[str, Any]]:
        return 503, {"error": "service unavailable"}

    store = QdrantVectorStore(collection_name="broken", transport=failing_transport)
    with pytest.raises(ADPError, match="HTTP 503"):
        await store.search([0.1, 0.2], top_k=2)


async def test_retriever_with_and_without_reranker() -> None:
    embedder = HashSemanticEmbedder()
    store = InMemoryVectorStore()
    corpus = build_logistics_corpus()
    await store.upsert(
        corpus,
        await embedder.embed_documents([doc.to_index_text() for doc in corpus]),
    )

    dense_no_rerank = Retriever(embedder=embedder, vector_store=store)
    res_plain = await dense_no_rerank.run(
        RetrievalQuery(query_text="cold-chain pharmaceutical CIF", top_k=3, fetch_k=6)
    )
    assert res_plain.strategy == "dense"
    assert res_plain.reranked is False
    assert len(res_plain.documents) == 3

    mock_client = MockLLMClient(
        rules=[
            MockRule(
                task_tag="retriever_rerank",
                response_text=json.dumps(
                    {
                        "judgments": [
                            {
                                "doc_id": "INCOTERM-CIF-2020",
                                "relevance_score": 0.99,
                                "rationale": "Exact CIF 2020 insurance endorsement rule.",
                            },
                            {
                                "doc_id": "TARIFF-3004.90",
                                "relevance_score": 0.94,
                                "rationale": "Exact cold-chain pharma HS 3004.90 tariff.",
                            },
                        ]
                    }
                ),
            )
        ]
    )
    reranker = RelevanceReranker(mock_client)
    dense_with_rerank = Retriever(embedder=embedder, vector_store=store, reranker=reranker)
    res_reranked = await dense_with_rerank.run(
        RetrievalQuery(query_text="cold-chain pharmaceutical CIF", top_k=2, fetch_k=6)
    )
    assert res_reranked.reranked is True
    assert res_reranked.candidate_count == 6
    assert len(res_reranked.documents) == 2
    assert res_reranked.documents[0].document.doc_id == "INCOTERM-CIF-2020"
    assert res_reranked.documents[0].source == "reranked"
    assert res_reranked.documents[0].rerank_reason is not None
