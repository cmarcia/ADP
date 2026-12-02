"""End-to-end SupplyChainAdvisoryEngine orchestrating all three Retriever variants."""

import asyncio
from collections.abc import Sequence

from adp_patterns.core.element import Element
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.retriever.bm25_sparse_index import BM25SparseIndex
from adp_patterns.patterns.retriever.corpus import build_logistics_corpus
from adp_patterns.patterns.retriever.customs_advisory_element import (
    CustomsAdvisoryElement,
)
from adp_patterns.patterns.retriever.embedding_provider import EmbeddingProvider
from adp_patterns.patterns.retriever.hash_semantic_embedder import HashSemanticEmbedder
from adp_patterns.patterns.retriever.hybrid_retriever import HybridRetriever
from adp_patterns.patterns.retriever.in_memory_vector_store import InMemoryVectorStore
from adp_patterns.patterns.retriever.models import (
    KnowledgeDocument,
    RetrievalQuery,
    ShipmentAdvisoryRequest,
    SupplyChainAdvisoryReport,
)
from adp_patterns.patterns.retriever.query_reformulator_element import (
    QueryReformulatorElement,
)
from adp_patterns.patterns.retriever.relevance_reranker import RelevanceReranker
from adp_patterns.patterns.retriever.resampling_retriever import ResamplingRetriever
from adp_patterns.patterns.retriever.retrieval_relevance_evaluator import (
    RetrievalRelevanceEvaluator,
)
from adp_patterns.patterns.retriever.retriever import Retriever
from adp_patterns.patterns.retriever.vector_store import VectorStore


class SupplyChainAdvisoryEngine(
    Element[ShipmentAdvisoryRequest, SupplyChainAdvisoryReport]
):
    """Global Logistics & Supply Chain Advisory orchestrator demonstrating Pattern 05."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        embedder: EmbeddingProvider | None = None,
        vector_store: VectorStore | None = None,
        bm25_index: BM25SparseIndex | None = None,
        documents: Sequence[KnowledgeDocument] | None = None,
        enable_reranker: bool = True,
        n_max_trials: int = 3,
        rrf_k: int = 60,
        name: str = "supply_chain_advisory_engine",
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._embedder: EmbeddingProvider = embedder or HashSemanticEmbedder()
        self._vector_store: VectorStore = vector_store or InMemoryVectorStore()
        self._bm25_index: BM25SparseIndex = bm25_index or BM25SparseIndex()
        self._documents: tuple[KnowledgeDocument, ...] = (
            tuple(documents) if documents is not None else build_logistics_corpus()
        )
        self._indexed = False

        self._reranker = RelevanceReranker(llm_client) if enable_reranker else None
        self._dense_retriever = Retriever(
            embedder=self._embedder,
            vector_store=self._vector_store,
            reranker=self._reranker,
        )
        self._hybrid_retriever = HybridRetriever(
            embedder=self._embedder,
            vector_store=self._vector_store,
            bm25_index=self._bm25_index,
            reranker=self._reranker,
            rrf_k=rrf_k,
        )
        self._relevance_evaluator = RetrievalRelevanceEvaluator(llm_client)
        self._query_reformulator = QueryReformulatorElement(llm_client)
        self._resampling_retriever = ResamplingRetriever(
            base_retriever=self._hybrid_retriever,
            relevance_evaluator=self._relevance_evaluator,
            query_reformulator=self._query_reformulator,
            n_max_trials=n_max_trials,
        )
        self._advisory_element = CustomsAdvisoryElement(llm_client)

    @property
    def vector_backend(self) -> str:
        """Identifier of the active VectorStore backend."""
        return self._vector_store.backend_name

    async def index_corpus(
        self,
        documents: Sequence[KnowledgeDocument] | None = None,
    ) -> int:
        """Embed and index the logistics corpus into both VectorStore and BM25SparseIndex."""
        docs = tuple(documents) if documents is not None else self._documents
        if not docs:
            self._indexed = True
            return 0

        texts = [doc.to_index_text() for doc in docs]
        embeddings = await self._embedder.embed_documents(texts)
        await self._vector_store.upsert(docs, embeddings)
        self._bm25_index.index_documents(docs)
        self._indexed = True
        return len(docs)

    async def run(
        self,
        input_data: ShipmentAdvisoryRequest,
    ) -> SupplyChainAdvisoryReport:
        """Run Dense, Hybrid, and Resampling retrievers, then synthesize a grounded advisory."""
        if not self._indexed:
            await self.index_corpus()

        query = RetrievalQuery(
            query_text=input_data.query,
            top_k=input_data.top_k,
            fetch_k=max(8, input_data.top_k * 2),
            category_filter=input_data.category_filter,
        )

        dense_result, hybrid_result = await asyncio.gather(
            self._dense_retriever.run(query),
            self._hybrid_retriever.run(query),
        )
        resampling_result = await self._resampling_retriever.run(query)
        advisory = await self._advisory_element.run((input_data, resampling_result))

        return SupplyChainAdvisoryReport(
            shipment_id=input_data.shipment_id,
            query=input_data.query,
            vector_backend=self._vector_store.backend_name,
            dense_retrieval=dense_result,
            hybrid_retrieval=hybrid_result,
            resampling_retrieval=resampling_result,
            advisory=advisory,
        )
