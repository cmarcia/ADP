"""Zero-setup pure-Python in-memory vector store using exact cosine similarity."""

from collections.abc import Mapping, Sequence

from adp_patterns.patterns.retriever.fusion import cosine_similarity
from adp_patterns.patterns.retriever.models import (
    DocumentCategory,
    KnowledgeDocument,
    RetrievedDocument,
)


class InMemoryVectorStore:
    """In-memory VectorStore adapter supporting cosine similarity and metadata filtering."""

    def __init__(self) -> None:
        self._entries: dict[str, tuple[KnowledgeDocument, tuple[float, ...]]] = {}

    @property
    def backend_name(self) -> str:
        """Identifier for the in-memory vector store backend."""
        return "in_memory"

    @property
    def document_count(self) -> int:
        """Number of unique documents currently indexed."""
        return len(self._entries)

    async def upsert(
        self,
        documents: Sequence[KnowledgeDocument],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Idempotently upsert documents and their dense embeddings keyed by doc_id."""
        if len(documents) != len(embeddings):
            raise ValueError(
                f"Document count ({len(documents)}) must match embedding count ({len(embeddings)})."
            )
        for doc, emb in zip(documents, embeddings, strict=True):
            self._entries[doc.doc_id] = (doc, tuple(float(v) for v in emb))
        return len(documents)

    async def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        category_filter: DocumentCategory | None = None,
        metadata_filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedDocument]:
        """Search indexed documents by exact cosine similarity with optional filters."""
        if top_k < 1 or not self._entries:
            return []

        scored: list[tuple[float, KnowledgeDocument]] = []
        for doc, emb in self._entries.values():
            if category_filter is not None and doc.category != category_filter:
                continue
            if metadata_filters and any(
                doc.metadata.get(key) != value for key, value in metadata_filters.items()
            ):
                continue
            score = cosine_similarity(query_embedding, emb)
            scored.append((score, doc))

        scored.sort(key=lambda item: (-item[0], item[1].doc_id))
        return [
            RetrievedDocument(
                document=doc,
                score=score,
                source="dense_in_memory",
                rank=rank,
            )
            for rank, (score, doc) in enumerate(scored[:top_k], start=1)
        ]
