"""Unit tests for DPR compositional variants: DecomposeVoter, DecomposeRetriever, and RPR."""

from collections.abc import Awaitable, Callable

import pytest

from adp_patterns.core import Element, MockLLMClient
from adp_patterns.patterns.dpr import (
    DecomposeRetrievalRequest,
    DecomposeRetriever,
    DecomposeVoter,
    IncidentTelemetryBundle,
    RemediationRecomposerElement,
    RetrieverProcessRecompose,
    RootCauseDomain,
    RootCauseVote,
    RootCauseVoterElement,
    RunbookAnalyzerElement,
    TelemetryDecomposer,
    TelemetryFragment,
    build_dpr_mock_rules,
    build_sample_outage_request,
    build_sre_runbook_corpus,
)
from adp_patterns.patterns.retriever import (
    BM25SparseIndex,
    DocumentCategory,
    HashSemanticEmbedder,
    HybridRetriever,
    InMemoryVectorStore,
    KnowledgeDocument,
    RetrievalQuery,
    RetrievalResult,
)
from adp_patterns.patterns.voter import reconcile_majority_votes


class _AsyncFnElement[InputT, OutputT](Element[InputT, OutputT]):
    """Minimal async callable Element adapter for unit tests."""

    def __init__(self, name: str, fn: Callable[[InputT], Awaitable[OutputT]]) -> None:
        super().__init__(name=name)
        self._fn = fn

    async def run(self, input_data: InputT) -> OutputT:
        return await self._fn(input_data)


def _fragment_to_doc(fragment: TelemetryFragment) -> KnowledgeDocument:
    return KnowledgeDocument(
        doc_id=fragment.fragment_id,
        title=f"{fragment.incident_id} {fragment.modality.value} {fragment.window_label}",
        content=fragment.to_text(),
        category=DocumentCategory.TELEMETRY,
        metadata={
            "incident_id": fragment.incident_id,
            "modality": fragment.modality.value,
        },
    )


async def test_decompose_voter_reconciles_votes_with_shannon_entropy() -> None:
    request = build_sample_outage_request()
    client = MockLLMClient(rules=build_dpr_mock_rules())

    decompose_voter = DecomposeVoter(
        decomposer=TelemetryDecomposer(window_minutes=15, overlap_minutes=3),
        voter_element=RootCauseVoterElement(client),
        reconcile=lambda votes: reconcile_majority_votes(
            votes,
            label_extractor=lambda vote: vote.domain.value,
            escalate_entropy_threshold=0.65,
        ),
        max_concurrency=4,
    )

    result = await decompose_voter.run(request.telemetry_bundle)

    assert result.total_votes == 12
    assert result.winning_label == RootCauseDomain.DATABASE_CONNECTION_POOL.value
    assert result.vote_counts[RootCauseDomain.DATABASE_CONNECTION_POOL.value] == 9
    assert result.vote_counts[RootCauseDomain.KUBERNETES_AUTOSCALING_THRASH.value] == 3
    assert result.agreement_ratio == pytest.approx(0.75, abs=1e-6)
    assert result.is_unanimous is False
    assert result.shannon_entropy_bits > 0.0
    assert result.normalized_entropy < 0.65
    assert result.requires_escalation is False
    assert isinstance(result.winning_vote, RootCauseVote)


async def test_decompose_retriever_finds_forensic_needle_and_isolates_ephemeral_indexes() -> None:
    request = build_sample_outage_request()
    embedder = HashSemanticEmbedder()

    decompose_retriever = DecomposeRetriever[IncidentTelemetryBundle, TelemetryFragment](
        decomposer=TelemetryDecomposer(window_minutes=15, overlap_minutes=3),
        document_adapter=_fragment_to_doc,
        embedder=embedder,
    )

    forensic_req = DecomposeRetrievalRequest[IncidentTelemetryBundle](
        source=request.telemetry_bundle,
        query=RetrievalQuery(
            query_text="checkout-svc v4.18.2 commit=9f3c2a1 pgbouncer max_client_conn=500",
            top_k=3,
            fetch_k=6,
            category_filter=DocumentCategory.TELEMETRY,
        ),
    )
    result_first = await decompose_retriever.run(forensic_req)

    assert result_first.strategy == "hybrid"
    assert len(result_first.documents) == 3
    top_content = result_first.documents[0].document.content
    assert "9f3c2a1" in top_content
    assert "v4.18.2" in top_content

    # Second run on an unrelated synthetic bundle must not see INC-2026-0418 documents.
    other_bundle = request.telemetry_bundle.model_copy(
        update={
            "incident_id": "INC-2026-9999",
            "events": (
                request.telemetry_bundle.events[0].model_copy(
                    update={
                        "event_id": "EVT-ISO-1",
                        "message": "Isolated synthetic event for ephemeral index verification.",
                        "attributes": {"release": "v9.0.0"},
                    }
                ),
            ),
        }
    )
    second_req = DecomposeRetrievalRequest[IncidentTelemetryBundle](
        source=other_bundle,
        query=RetrievalQuery(
            query_text="checkout-svc v4.18.2 commit=9f3c2a1 isolated synthetic",
            top_k=3,
            fetch_k=6,
            category_filter=DocumentCategory.TELEMETRY,
        ),
    )
    result_second = await decompose_retriever.run(second_req)

    assert all(
        doc.document.metadata["incident_id"] == "INC-2026-9999"
        for doc in result_second.documents
    )
    assert all("INC-2026-0418" not in doc.document.doc_id for doc in result_second.documents)


async def test_retriever_process_recompose_end_to_end_and_empty_retrieval_error() -> None:
    client = MockLLMClient(rules=build_dpr_mock_rules())
    embedder = HashSemanticEmbedder()
    vector_store = InMemoryVectorStore()
    bm25_index = BM25SparseIndex()

    runbooks = build_sre_runbook_corpus()
    embeddings = await embedder.embed_documents([doc.to_index_text() for doc in runbooks])
    await vector_store.upsert(runbooks, embeddings)
    bm25_index.index_documents(runbooks)

    hybrid = HybridRetriever(
        embedder=embedder,
        vector_store=vector_store,
        bm25_index=bm25_index,
    )
    rpr = RetrieverProcessRecompose(
        retriever=hybrid,
        processor=RunbookAnalyzerElement(client),
        recomposer=RemediationRecomposerElement(client),
        max_concurrency=3,
    )

    plan = await rpr.run(
        RetrievalQuery(
            query_text="PgBouncer transaction pool exhaustion idle in transaction canary rollback",
            top_k=3,
            fetch_k=6,
            category_filter=DocumentCategory.RUNBOOK,
        )
    )

    assert "RB-PG-001" in plan.cited_runbook_ids
    assert len(plan.immediate_actions) >= 1
    assert len(plan.preventive_actions) >= 1
    assert len(plan.rollback_triggers) >= 1

    # Verify empty retrieval raises ValueError.
    async def _empty_retriever(query: RetrievalQuery) -> RetrievalResult:
        return RetrievalResult(
            original_query=query.query_text,
            effective_query=query.query_text,
            strategy="empty",
            documents=(),
            candidate_count=0,
        )

    failing_rpr = RetrieverProcessRecompose(
        retriever=_AsyncFnElement("empty_retriever", _empty_retriever),
        processor=RunbookAnalyzerElement(client),
        recomposer=RemediationRecomposerElement(client),
    )
    with pytest.raises(ValueError, match="zero documents"):
        await failing_rpr.run(RetrievalQuery(query_text="nonexistent topic"))
