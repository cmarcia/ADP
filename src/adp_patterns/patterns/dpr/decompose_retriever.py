"""DecomposeRetriever composing DPR decomposition with an ephemeral Chapter 7 HybridRetriever."""

from collections.abc import Callable

from adp_patterns.core.element import Element
from adp_patterns.patterns.dpr.models import DecomposeRetrievalRequest
from adp_patterns.patterns.retriever.bm25_sparse_index import BM25SparseIndex
from adp_patterns.patterns.retriever.embedding_provider import EmbeddingProvider
from adp_patterns.patterns.retriever.hybrid_retriever import HybridRetriever
from adp_patterns.patterns.retriever.in_memory_vector_store import InMemoryVectorStore
from adp_patterns.patterns.retriever.models import KnowledgeDocument, RetrievalResult
from adp_patterns.patterns.retriever.relevance_reranker import RelevanceReranker


class DecomposeRetriever[InputT, FragmentT](
    Element[DecomposeRetrievalRequest[InputT], RetrievalResult]
):
    """Build a fresh per-request dense + BM25 hybrid index over decomposed fragments."""

    def __init__(
        self,
        *,
        decomposer: Element[InputT, list[FragmentT]],
        document_adapter: Callable[[FragmentT], KnowledgeDocument],
        embedder: EmbeddingProvider,
        reranker: RelevanceReranker | None = None,
        rrf_k: int = 60,
        name: str = "decompose_retriever",
    ) -> None:
        if rrf_k <= 0:
            raise ValueError(f"DecomposeRetriever requires rrf_k > 0, got {rrf_k}.")
        super().__init__(name=name)
        self._decomposer = decomposer
        self._document_adapter = document_adapter
        self._embedder = embedder
        self._reranker = reranker
        self._rrf_k = rrf_k

    async def run(self, input_data: DecomposeRetrievalRequest[InputT]) -> RetrievalResult:
        """Decompose source into an ephemeral hybrid index and run needle retrieval."""
        fragments = await self._decomposer.run(input_data.source)
        if not fragments:
            raise ValueError("Decomposer produced zero fragments for ephemeral indexing.")

        documents = [self._document_adapter(fragment) for fragment in fragments]

        # Fresh ephemeral indexes per invocation guarantee zero cross-request bleed.
        vector_store = InMemoryVectorStore()
        bm25_index = BM25SparseIndex()

        texts = [doc.to_index_text() for doc in documents]
        embeddings = await self._embedder.embed_documents(texts)
        await vector_store.upsert(documents, embeddings)
        bm25_index.index_documents(documents)

        hybrid_retriever = HybridRetriever(
            embedder=self._embedder,
            vector_store=vector_store,
            bm25_index=bm25_index,
            reranker=self._reranker,
            rrf_k=self._rrf_k,
            name=f"{self.name}_ephemeral_hybrid",
        )
        return await hybrid_retriever.run(input_data.query)
