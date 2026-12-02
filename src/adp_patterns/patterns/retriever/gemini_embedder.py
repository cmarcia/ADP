"""Live Google Gemini embedding adapter built on the google-genai async SDK."""

import asyncio
from collections.abc import Sequence
from types import TracebackType
from typing import Self

from google import genai
from google.genai import types

from adp_patterns.core.errors import LLMClientError


class GeminiEmbedder:
    """Async EmbeddingProvider targeting Google Gemini via google-genai client.aio."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-embedding-001",
        dimensions: int = 768,
        timeout_seconds: float = 60.0,
    ) -> None:
        if not api_key:
            raise LLMClientError("GeminiEmbedder requires a non-empty api_key.")
        if dimensions < 1:
            raise ValueError("GeminiEmbedder requires dimensions >= 1.")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._dimensions = dimensions
        self._timeout_seconds = timeout_seconds

    @property
    def dimensions(self) -> int:
        """Configured output dimensionality for Gemini embeddings."""
        return self._dimensions

    async def _embed_with_task(
        self,
        contents: list[str],
        task_type: str,
    ) -> list[list[float]]:
        if not contents:
            return []
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self._dimensions,
        )
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.embed_content(
                    model=self._model,
                    contents=contents,
                    config=config,
                ),
                timeout=self._timeout_seconds,
            )
        except Exception as exc:
            raise LLMClientError(f"Gemini embed_content call failed: {exc}") from exc

        embeddings = response.embeddings or []
        if len(embeddings) != len(contents):
            raise LLMClientError(
                f"Gemini returned {len(embeddings)} embeddings for {len(contents)} inputs."
            )
        vectors: list[list[float]] = []
        for item in embeddings:
            if not item.values:
                raise LLMClientError("Gemini returned an empty embedding vector.")
            vectors.append(list(item.values))
        return vectors

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed corpus documents with RETRIEVAL_DOCUMENT task type."""
        return await self._embed_with_task(list(texts), task_type="RETRIEVAL_DOCUMENT")

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single retrieval query with RETRIEVAL_QUERY task type."""
        vectors = await self._embed_with_task([text], task_type="RETRIEVAL_QUERY")
        return vectors[0]

    async def aclose(self) -> None:
        """Close the underlying google-genai async transport cleanly."""
        await self._client.aio.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()
