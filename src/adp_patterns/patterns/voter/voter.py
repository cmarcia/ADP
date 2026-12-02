"""Generic Voter Element dispatching N parallel calls to a single worker."""

import asyncio
from collections.abc import Callable, Sequence

from adp_patterns.core import Element


class Voter[InputT, VoteT, ResultT](Element[InputT, ResultT]):
    """Run a single worker Element N times in parallel and reconcile deterministically."""

    def __init__(
        self,
        name: str,
        worker: Element[InputT, VoteT],
        reconcile: Callable[[Sequence[VoteT]], ResultT],
        *,
        n_votes: int = 5,
        perturbation: Callable[[InputT, int], InputT] | None = None,
    ) -> None:
        if n_votes < 1:
            raise ValueError(f"n_votes must be >= 1, got {n_votes}.")
        super().__init__(name=name)
        self.worker = worker
        self._reconcile = reconcile
        self.n_votes = n_votes
        self._perturbation = perturbation

    async def run(self, input_data: InputT) -> ResultT:
        """Dispatch N independent parallel worker runs and reconcile all votes."""
        if self._perturbation is not None:
            inputs = [self._perturbation(input_data, idx) for idx in range(self.n_votes)]
        else:
            inputs = [input_data for _ in range(self.n_votes)]

        votes = await asyncio.gather(*(self.worker.run(item) for item in inputs))
        return self._reconcile(list(votes))
