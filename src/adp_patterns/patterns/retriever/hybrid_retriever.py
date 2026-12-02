"""HybridRetriever combining concurrent dense + BM25 search via Reciprocal Rank Fusion."""

import asyncio

from adp_patterns.core.element import Element
from adp_patterns.patterns.retriever.bm25_sparse_index import BM25SparseIndex
from adp_patterns.patterns.retriever.embedding_provider import EmbeddingProvider
from adp_patterns.patterns.retriever.fusion import reciprocal_rank_fusion
from adp_patterns.patterns.retriever.models import (
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
)
from adp_patterns.patterns.retriever.relevance_reranker import RelevanceReranker
from adp_patterns.patterns.retriever.vector_store import VectorStore


class HybridRetriever(Element[RetrievalQuery, RetrievalResult]):
    """Parallel dense + BM25 retriever fused via RRF with optional Stage 3 reranking."""

    def __init__(
        self,
        embedder: EmbeddingProvider,
        vector_store: VectorStore,
        bm25_index: BM25SparseIndex,
        *,
        reranker: RelevanceReranker | None = None,
        rrf_k: int = 60,
        name: str = "hybrid_retriever",
    ) -> None:
        super().__init__(name=name)
        if rrf_k <= 0:
            raise ValueError("HybridRetriever requires rrf_k > 0.")
        self._embedder = embedder
        self._vector_store = vector_store
        self._bm25_index = bm25_index
        self._reranker = reranker
        self._rrf_k = rrf_k

    async def _run_dense_branch(
        self,
        query: RetrievalQuery,
        fetch_limit: int,
    ) -> list[RetrievedDocument]:
        query_embedding = await self._embedder.embed_query(query.query_text)
        return await self._vector_store.search(
            query_embedding,
            top_k=fetch_limit,
            category_filter=query.category_filter,
            metadata_filters=query.metadata_filters or None,
        )

    async def _run_sparse_branch(
        self,
        query: RetrievalQuery,
        fetch_limit: int,
    ) -> list[RetrievedDocument]:
        return await asyncio.to_thread(
            self._bm25_index.search,
            query.query_text,
            top_k=fetch_limit,
            category_filter=query.category_filter,
            metadata_filters=query.metadata_filters or None,
        )

    async def run(self, input_data: RetrievalQuery) -> RetrievalResult:
        """Execute dense and BM25 branches concurrently, fuse with RRF, and optionally rerank."""
        fetch_limit = max(input_data.fetch_k, input_data.top_k)
        dense_hits, sparse_hits = await asyncio.gather(
            self._run_dense_branch(input_data, fetch_limit),
            self._run_sparse_branch(input_data, fetch_limit),
        )

        fused = reciprocal_rank_fusion(
            [dense_hits, sparse_hits],
            k=self._rrf_k,
            top_k=fetch_limit if self._reranker is not None else input_data.top_k,
        )

        reranked = False
        if self._reranker is not None and fused:
            final_docs = await self._reranker.rerank(
                input_data.query_text,
                fused,
                top_k=input_data.top_k,
            )
            reranked = True
        else:
            final_docs = fused[: input_data.top_k]

        return RetrievalResult(
            original_query=input_data.query_text,
            effective_query=input_data.query_text,
            strategy="hybrid",
            documents=tuple(final_docs),
            candidate_count=len(fused),
            reranked=reranked,
            trials_used=1,
            queries_tried=(input_data.query_text,),
        )
