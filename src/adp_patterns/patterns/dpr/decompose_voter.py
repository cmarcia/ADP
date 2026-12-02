"""DecomposeVoter composing DPR decomposition with Chapter 6 deterministic voting."""

import asyncio
from collections.abc import Callable, Sequence

from adp_patterns.core.element import Element


class DecomposeVoter[InputT, FragmentT, VoteT, ResultT](Element[InputT, ResultT]):
    """Decompose input into fragments, vote on each concurrently, and reconcile votes."""

    def __init__(
        self,
        *,
        decomposer: Element[InputT, list[FragmentT]],
        voter_element: Element[FragmentT, VoteT],
        reconcile: Callable[[Sequence[VoteT]], ResultT],
        max_concurrency: int | None = None,
        name: str = "decompose_voter",
    ) -> None:
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency}.")
        super().__init__(name=name)
        self._decomposer = decomposer
        self._voter_element = voter_element
        self._reconcile = reconcile
        self._max_concurrency = max_concurrency

    async def run(self, input_data: InputT) -> ResultT:
        """Decompose input, collect one vote per fragment concurrently, and reconcile."""
        fragments = await self._decomposer.run(input_data)
        if not fragments:
            raise ValueError("Decomposer produced zero fragments for voting.")

        if self._max_concurrency is not None:
            semaphore = asyncio.Semaphore(self._max_concurrency)

            async def _bounded_vote(fragment: FragmentT) -> VoteT:
                async with semaphore:
                    return await self._voter_element.run(fragment)

            votes = list(
                await asyncio.gather(*(_bounded_vote(frag) for frag in fragments))
            )
        else:
            votes = list(
                await asyncio.gather(*(self._voter_element.run(frag) for frag in fragments))
            )

        return self._reconcile(votes)
