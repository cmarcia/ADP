"""Generic CommitteeVoter Element fanning out to distinct judges with a shared objective."""

import asyncio
from collections.abc import Callable, Sequence

from adp_patterns.core import Element


class CommitteeVoter[InputT, VoteT, ResultT](Element[InputT, ResultT]):
    """Dispatch the same input to distinct committee members in parallel and reconcile."""

    def __init__(
        self,
        name: str,
        members: Sequence[Element[InputT, VoteT]],
        reconcile: Callable[[Sequence[VoteT]], ResultT],
    ) -> None:
        if not members:
            raise ValueError("members must be non-empty.")
        super().__init__(name=name)
        self.members: tuple[Element[InputT, VoteT], ...] = tuple(members)
        self._reconcile = reconcile

    async def run(self, input_data: InputT) -> ResultT:
        """Execute all committee members concurrently and reconcile their votes."""
        votes = await asyncio.gather(*(member.run(input_data) for member in self.members))
        return self._reconcile(list(votes))
