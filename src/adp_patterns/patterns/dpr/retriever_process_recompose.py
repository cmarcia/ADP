"""RetrieverProcessRecompose composing a pre-indexed Retriever with DPR Process-Recompose."""

import asyncio

from adp_patterns.core.element import Element
from adp_patterns.patterns.retriever.models import (
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
)


class RetrieverProcessRecompose[IntermediateT, OutputT](Element[RetrievalQuery, OutputT]):
    """Retrieve relevant documents, process each concurrently, and recompose a unified output."""

    def __init__(
        self,
        *,
        retriever: Element[RetrievalQuery, RetrievalResult],
        processor: Element[RetrievedDocument, IntermediateT],
        recomposer: Element[list[IntermediateT], OutputT],
        max_concurrency: int | None = None,
        name: str = "retriever_process_recompose",
    ) -> None:
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}.")
        super().__init__(name=name)
        self._retriever = retriever
        self._processor = processor
        self._recomposer = recomposer
        self._max_concurrency = max_concurrency

    async def run(self, input_data: RetrievalQuery) -> OutputT:
        """Execute Stage 1 (Retrieve), Stage 2 (Concurrent Process), and Stage 3 (Recompose)."""
        retrieval_result = await self._retriever.run(input_data)
        if not retrieval_result.documents:
            raise ValueError("Retriever returned zero documents for processing.")

        if self._max_concurrency is not None:
            semaphore = asyncio.Semaphore(self._max_concurrency)

            async def _bounded_process(doc: RetrievedDocument) -> IntermediateT:
                async with semaphore:
                    return await self._processor.run(doc)

            intermediates = list(
                await asyncio.gather(
                    *(_bounded_process(doc) for doc in retrieval_result.documents)
                )
            )
        else:
            intermediates = list(
                await asyncio.gather(
                    *(self._processor.run(doc) for doc in retrieval_result.documents)
                )
            )

        return await self._recomposer.run(intermediates)
