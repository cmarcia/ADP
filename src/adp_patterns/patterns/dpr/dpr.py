"""Generic Decompose-Process-Recompose (DPR) orchestrator Element."""

import asyncio

from adp_patterns.core.element import Element


class DPR[InputT, FragmentT, IntermediateT, OutputT](Element[InputT, OutputT]):
    """Decompose a large input into fragments, process concurrently, and recompose."""

    def __init__(
        self,
        *,
        decomposer: Element[InputT, list[FragmentT]],
        processor: Element[FragmentT, IntermediateT],
        recomposer: Element[list[IntermediateT], OutputT],
        max_concurrency: int | None = None,
        name: str = "dpr",
    ) -> None:
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}.")
        super().__init__(name=name)
        self._decomposer = decomposer
        self._processor = processor
        self._recomposer = recomposer
        self._max_concurrency = max_concurrency

    async def run(self, input_data: InputT) -> OutputT:
        """Execute Stage 1 (Decompose), Stage 2 (Process), and Stage 3 (Recompose)."""
        fragments = await self._decomposer.run(input_data)
        if not fragments:
            raise ValueError("Decomposer produced zero fragments.")

        if self._max_concurrency is not None:
            semaphore = asyncio.Semaphore(self._max_concurrency)

            async def _bounded_process(fragment: FragmentT) -> IntermediateT:
                async with semaphore:
                    return await self._processor.run(fragment)

            intermediates = list(
                await asyncio.gather(*(_bounded_process(frag) for frag in fragments))
            )
        else:
            intermediates = list(
                await asyncio.gather(*(self._processor.run(frag) for frag in fragments))
            )

        return await self._recomposer.run(intermediates)
