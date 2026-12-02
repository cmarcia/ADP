"""Core Errand pattern: parallel subtask fan-out with deterministic reconciliation."""

import asyncio
from collections.abc import Callable, Sequence
from typing import Any

from adp_patterns.core import Element


class Errand[InputT, OutputT](Element[InputT, OutputT]):
    """Stateless processing unit executing subtasks concurrently via asyncio.gather.

    Intermediate prompts, scratchpads, and raw LLM traces are discarded at the
    boundary; only the reconciled OutputT is returned to downstream stages.
    """

    def __init__(
        self,
        name: str,
        subtasks: Sequence[Element[InputT, Any]],
        reconcile: Callable[[InputT, Sequence[Any]], OutputT],
    ) -> None:
        super().__init__(name=name)
        if not subtasks:
            raise ValueError("Errand requires at least one subtask.")
        self._subtasks: tuple[Element[InputT, Any], ...] = tuple(subtasks)
        self._reconcile = reconcile

    async def run(self, input_data: InputT) -> OutputT:
        """Execute all subtasks in parallel and reconcile results deterministically."""
        results = await asyncio.gather(
            *(subtask.run(input_data) for subtask in self._subtasks)
        )
        return self._reconcile(input_data, results)
