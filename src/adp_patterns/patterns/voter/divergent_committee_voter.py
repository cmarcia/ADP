"""Generic DivergentCommitteeVoter (loose ensemble) preserving non-overlapping findings."""

import asyncio
from collections.abc import Callable, Sequence

from adp_patterns.core import Element


class DivergentCommitteeVoter[InputT, FindingT, ResultT](Element[InputT, ResultT]):
    """Fan out to specialists with divergent objectives and aggregate non-reductively."""

    def __init__(
        self,
        name: str,
        specialists: Sequence[Element[InputT, FindingT]],
        aggregate: Callable[[Sequence[FindingT]], ResultT],
    ) -> None:
        if not specialists:
            raise ValueError("specialists must be non-empty.")
        super().__init__(name=name)
        self.specialists: tuple[Element[InputT, FindingT], ...] = tuple(specialists)
        self._aggregate = aggregate

    async def run(self, input_data: InputT) -> ResultT:
        """Execute all divergent specialists concurrently and aggregate all findings."""
        findings = await asyncio.gather(
            *(specialist.run(input_data) for specialist in self.specialists)
        )
        return self._aggregate(list(findings))
