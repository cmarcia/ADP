"""OutagePostmortemEngine orchestrating all four DPR pipelines concurrently."""

import asyncio
from collections.abc import Sequence

from adp_patterns.core.element import Element
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.decompose_retriever import DecomposeRetriever
from adp_patterns.patterns.dpr.decompose_voter import DecomposeVoter
from adp_patterns.patterns.dpr.dpr import DPR
from adp_patterns.patterns.dpr.fragment_analyzer_element import FragmentAnalyzerElement
from adp_patterns.patterns.dpr.models import (
    DecomposeRetrievalRequest,
    FragmentFinding,
    IncidentTelemetryBundle,
    OutageAnalysisRequest,
    OutagePostmortemReport,
    PostmortemSynthesis,
    RemediationPlan,
    RootCauseVote,
    RunbookActionExtract,
    TelemetryFragment,
)
from adp_patterns.patterns.dpr.postmortem_recomposer_element import (
    PostmortemRecomposerElement,
)
from adp_patterns.patterns.dpr.remediation_recomposer_element import (
    RemediationRecomposerElement,
)
from adp_patterns.patterns.dpr.retriever_process_recompose import (
    RetrieverProcessRecompose,
)
from adp_patterns.patterns.dpr.root_cause_voter_element import RootCauseVoterElement
from adp_patterns.patterns.dpr.runbook_analyzer_element import RunbookAnalyzerElement
from adp_patterns.patterns.dpr.runbook_corpus import build_sre_runbook_corpus
from adp_patterns.patterns.dpr.telemetry_decomposer import TelemetryDecomposer
from adp_patterns.patterns.retriever.bm25_sparse_index import BM25SparseIndex
from adp_patterns.patterns.retriever.embedding_provider import EmbeddingProvider
from adp_patterns.patterns.retriever.hash_semantic_embedder import HashSemanticEmbedder
from adp_patterns.patterns.retriever.hybrid_retriever import HybridRetriever
from adp_patterns.patterns.retriever.in_memory_vector_store import InMemoryVectorStore
from adp_patterns.patterns.retriever.models import (
    DocumentCategory,
    KnowledgeDocument,
    RetrievalQuery,
)
from adp_patterns.patterns.voter.models import MajorityVoteResult
from adp_patterns.patterns.voter.reconciliation import reconcile_majority_votes


def _fragment_to_knowledge_document(fragment: TelemetryFragment) -> KnowledgeDocument:
    """Adapt a TelemetryFragment into a KnowledgeDocument for ephemeral hybrid indexing."""
    services = sorted({event.service for event in fragment.events})
    return KnowledgeDocument(
        doc_id=fragment.fragment_id,
        title=f"{fragment.incident_id} {fragment.modality.value} {fragment.window_label}",
        content=fragment.to_text(),
        category=DocumentCategory.TELEMETRY,
        metadata={
            "incident_id": fragment.incident_id,
            "modality": fragment.modality.value,
            "window_label": fragment.window_label,
            "services": ",".join(services),
        },
    )


def _extract_root_cause_label(vote: RootCauseVote) -> str:
    return vote.domain.value


class OutagePostmortemEngine(Element[OutageAnalysisRequest, OutagePostmortemReport]):
    """Cloud SRE Incident Synthesizer running all four Chapter 8 DPR pipelines concurrently."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        embedder: EmbeddingProvider | None = None,
        runbook_documents: Sequence[KnowledgeDocument] | None = None,
        window_minutes: int = 15,
        overlap_minutes: int = 3,
        max_concurrency: int | None = 6,
        escalate_entropy_threshold: float = 0.65,
        rrf_k: int = 60,
        name: str = "outage_postmortem_engine",
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._embedder: EmbeddingProvider = embedder or HashSemanticEmbedder()
        self._runbook_documents: tuple[KnowledgeDocument, ...] = (
            tuple(runbook_documents)
            if runbook_documents is not None
            else build_sre_runbook_corpus()
        )
        self._runbooks_indexed = False

        self._decomposer = TelemetryDecomposer(
            window_minutes=window_minutes,
            overlap_minutes=overlap_minutes,
        )

        # Pipeline 1: Core DPR (Decompose -> Concurrent Fragment Analysis -> Recompose Postmortem)
        self._core_dpr: DPR[
            IncidentTelemetryBundle,
            TelemetryFragment,
            FragmentFinding,
            PostmortemSynthesis,
        ] = DPR(
            decomposer=self._decomposer,
            processor=FragmentAnalyzerElement(llm_client),
            recomposer=PostmortemRecomposerElement(llm_client),
            max_concurrency=max_concurrency,
            name="core_postmortem_dpr",
        )

        # Pipeline 2: DecomposeVoter (Decompose -> Per-Fragment RootCauseVote -> Ch 6 Majority Vote)
        def _reconcile_root_causes(
            votes: Sequence[RootCauseVote],
        ) -> MajorityVoteResult[RootCauseVote]:
            return reconcile_majority_votes(
                votes,
                label_extractor=_extract_root_cause_label,
                escalate_entropy_threshold=escalate_entropy_threshold,
            )

        self._decompose_voter: DecomposeVoter[
            IncidentTelemetryBundle,
            TelemetryFragment,
            RootCauseVote,
            MajorityVoteResult[RootCauseVote],
        ] = DecomposeVoter(
            decomposer=self._decomposer,
            voter_element=RootCauseVoterElement(llm_client),
            reconcile=_reconcile_root_causes,
            max_concurrency=max_concurrency,
            name="root_cause_decompose_voter",
        )

        # Pipeline 3: DecomposeRetriever (Decompose -> Ephemeral Dense + BM25 HybridRetriever)
        self._decompose_retriever: DecomposeRetriever[
            IncidentTelemetryBundle,
            TelemetryFragment,
        ] = DecomposeRetriever(
            decomposer=self._decomposer,
            document_adapter=_fragment_to_knowledge_document,
            embedder=self._embedder,
            rrf_k=rrf_k,
            name="forensic_decompose_retriever",
        )

        # Pipeline 4: RetrieverProcessRecompose (Pre-Indexed SRE Runbooks -> Extract -> Recompose)
        self._runbook_vector_store = InMemoryVectorStore()
        self._runbook_bm25_index = BM25SparseIndex()
        self._runbook_retriever = HybridRetriever(
            embedder=self._embedder,
            vector_store=self._runbook_vector_store,
            bm25_index=self._runbook_bm25_index,
            rrf_k=rrf_k,
            name="sre_runbook_hybrid_retriever",
        )
        self._retriever_process_recompose: RetrieverProcessRecompose[
            RunbookActionExtract,
            RemediationPlan,
        ] = RetrieverProcessRecompose(
            retriever=self._runbook_retriever,
            processor=RunbookAnalyzerElement(llm_client),
            recomposer=RemediationRecomposerElement(llm_client),
            max_concurrency=max_concurrency,
            name="runbook_retriever_process_recompose",
        )

    async def index_runbooks(
        self,
        documents: Sequence[KnowledgeDocument] | None = None,
    ) -> int:
        """Embed and index the curated SRE runbook corpus for Pipeline 4."""
        docs = tuple(documents) if documents is not None else self._runbook_documents
        if not docs:
            self._runbooks_indexed = True
            return 0

        texts = [doc.to_index_text() for doc in docs]
        embeddings = await self._embedder.embed_documents(texts)
        await self._runbook_vector_store.upsert(docs, embeddings)
        self._runbook_bm25_index.index_documents(docs)
        self._runbooks_indexed = True
        return len(docs)

    async def run(self, input_data: OutageAnalysisRequest) -> OutagePostmortemReport:
        """Execute all four DPR pipelines concurrently and emit OutagePostmortemReport."""
        if not self._runbooks_indexed:
            await self.index_runbooks()

        fragments = await self._decomposer.run(input_data.telemetry_bundle)
        if not fragments:
            raise ValueError("TelemetryDecomposer produced zero fragments.")

        forensic_request = DecomposeRetrievalRequest[IncidentTelemetryBundle](
            source=input_data.telemetry_bundle,
            query=RetrievalQuery(
                query_text=input_data.forensic_query,
                top_k=input_data.forensic_top_k,
                fetch_k=max(8, input_data.forensic_top_k * 2),
                category_filter=DocumentCategory.TELEMETRY,
            ),
        )
        runbook_query = RetrievalQuery(
            query_text=input_data.remediation_query,
            top_k=input_data.runbook_top_k,
            fetch_k=max(6, input_data.runbook_top_k * 2),
            category_filter=DocumentCategory.RUNBOOK,
        )

        postmortem, consensus, forensic_result, remediation_plan = await asyncio.gather(
            self._core_dpr.run(input_data.telemetry_bundle),
            self._decompose_voter.run(input_data.telemetry_bundle),
            self._decompose_retriever.run(forensic_request),
            self._retriever_process_recompose.run(runbook_query),
        )

        return OutagePostmortemReport(
            incident_id=input_data.telemetry_bundle.incident_id,
            fragment_count=len(fragments),
            postmortem=postmortem,
            root_cause_consensus=consensus,
            forensic_retrieval=forensic_result,
            remediation_plan=remediation_plan,
        )
