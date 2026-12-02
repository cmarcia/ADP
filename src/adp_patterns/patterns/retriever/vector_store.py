"""Structural VectorStore protocol for Pattern 05: Retriever."""

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable

from adp_patterns.patterns.retriever.models import (
    DocumentCategory,
    KnowledgeDocument,
    RetrievedDocument,
)


@runtime_checkable
class VectorStore(Protocol):
    """Port interface for dense vector storage and similarity search."""

    @property
    def backend_name(self) -> str:
        """Human-readable identifier of the backing vector store implementation."""
        ...

    async def upsert(
        self,
        documents: Sequence[KnowledgeDocument],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Insert or update documents alongside their dense embedding vectors."""
        ...

    async def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        category_filter: DocumentCategory | None = None,
        metadata_filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedDocument]:
        """Return the top_k most similar documents matching optional filters."""
        ...
