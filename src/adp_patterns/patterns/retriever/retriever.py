"""Canonical 3-stage dense Retriever Element (Chapter 7)."""

from adp_patterns.core.element import Element
from adp_patterns.patterns.retriever.embedding_provider import EmbeddingProvider
from adp_patterns.patterns.retriever.models import RetrievalQuery, RetrievalResult
from adp_patterns.patterns.retriever.relevance_reranker import RelevanceReranker
from adp_patterns.patterns.retriever.vector_store import VectorStore


class Retriever(Element[RetrievalQuery, RetrievalResult]):
    """3-stage dense retrieval pipeline: embed -> vector search -> optional reranker."""

    def __init__(
        self,
        embedder: EmbeddingProvider,
        vector_store: VectorStore,
        *,
        reranker: RelevanceReranker | None = None,
        name: str = "dense_retriever",
    ) -> None:
        super().__init__(name=name)
        self._embedder = embedder
        self._vector_store = vector_store
        self._reranker = reranker

    async def run(self, input_data: RetrievalQuery) -> RetrievalResult:
        """Execute Stage 1 (embed), Stage 2 (dense search), and Stage 3 (optional rerank)."""
        query_embedding = await self._embedder.embed_query(input_data.query_text)

        fetch_limit = (
            max(input_data.fetch_k, input_data.top_k)
            if self._reranker is not None
            else input_data.top_k
        )
        candidates = await self._vector_store.search(
            query_embedding,
            top_k=fetch_limit,
            category_filter=input_data.category_filter,
            metadata_filters=input_data.metadata_filters or None,
        )

        reranked = False
        if self._reranker is not None and candidates:
            final_docs = await self._reranker.rerank(
                input_data.query_text,
                candidates,
                top_k=input_data.top_k,
            )
            reranked = True
        else:
            final_docs = candidates[: input_data.top_k]

        return RetrievalResult(
            original_query=input_data.query_text,
            effective_query=input_data.query_text,
            strategy="dense",
            documents=tuple(final_docs),
            candidate_count=len(candidates),
            reranked=reranked,
            trials_used=1,
            queries_tried=(input_data.query_text,),
        )
