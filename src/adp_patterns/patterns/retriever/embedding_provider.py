"""Structural EmbeddingProvider protocol for Pattern 05: Retriever."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Port interface for converting text into dense embedding vectors."""

    @property
    def dimensions(self) -> int:
        """Dimensionality of the embedding vectors emitted by this provider."""
        ...

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed one or more corpus documents for indexing."""
        ...

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single retrieval query."""
        ...

    async def aclose(self) -> None:
        """Release any underlying network or transport resources."""
        ...
