"""Unit tests for the Core Errand class, including parallel execution verification."""

import asyncio
import time

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.errand import Errand


class DelayedEchoElement(Element[str, str]):
    """Test helper element that sleeps briefly to verify concurrent fan-out."""

    def __init__(self, name: str, delay_seconds: float, suffix: str) -> None:
        super().__init__(name=name)
        self._delay_seconds = delay_seconds
        self._suffix = suffix

    async def run(self, input_data: str) -> str:
        await asyncio.sleep(self._delay_seconds)
        return f"{input_data}:{self._suffix}"


async def test_errand_executes_subtasks_in_parallel_and_reconciles() -> None:
    subtasks = (
        DelayedEchoElement("task_a", delay_seconds=0.06, suffix="A"),
        DelayedEchoElement("task_b", delay_seconds=0.06, suffix="B"),
        DelayedEchoElement("task_c", delay_seconds=0.06, suffix="C"),
    )
    errand: Errand[str, str] = Errand(
        name="parallel_echo",
        subtasks=subtasks,
        reconcile=lambda original, results: f"{original}=>{'|'.join(results)}",
    )

    start = time.perf_counter()
    output = await errand.run("seed")
    elapsed = time.perf_counter() - start

    assert output == "seed=>seed:A|seed:B|seed:C"
    # Sequential execution would take >= 0.18s; parallel gather finishes well under 0.15s.
    assert elapsed < 0.15


def test_errand_requires_at_least_one_subtask() -> None:
    with pytest.raises(ValueError):
        Errand(name="empty_errand", subtasks=(), reconcile=lambda _, __: None)
