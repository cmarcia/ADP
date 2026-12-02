"""Unit tests for TelemetryDecomposer and core DPR parallel execution & concurrency control."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.dpr import (
    DPR,
    TelemetryDecomposer,
    TelemetryModality,
    build_sample_outage_request,
)


class _AsyncFnElement[InputT, OutputT](Element[InputT, OutputT]):
    """Minimal Element adapter wrapping an async callable for unit tests."""

    def __init__(self, name: str, fn: Callable[[InputT], Awaitable[OutputT]]) -> None:
        super().__init__(name=name)
        self._fn = fn

    async def run(self, input_data: InputT) -> OutputT:
        return await self._fn(input_data)


def test_telemetry_decomposer_validates_window_and_overlap_parameters() -> None:
    with pytest.raises(ValueError, match="window_minutes must be >= 1"):
        TelemetryDecomposer(window_minutes=0, overlap_minutes=0)

    with pytest.raises(ValueError, match="overlap_minutes must be >= 0"):
        TelemetryDecomposer(window_minutes=15, overlap_minutes=-1)

    with pytest.raises(ValueError, match="strictly less than"):
        TelemetryDecomposer(window_minutes=15, overlap_minutes=15)

    with pytest.raises(ValueError, match="strictly less than"):
        TelemetryDecomposer(window_minutes=10, overlap_minutes=12)


async def test_telemetry_decomposer_partitions_by_modality_and_overlapping_windows() -> None:
    request = build_sample_outage_request()
    decomposer = TelemetryDecomposer(window_minutes=15, overlap_minutes=3)

    fragments = await decomposer.run(request.telemetry_bundle)

    # 4 modalities x 3 15-minute windows (14:00-14:15, 14:15-14:30, 14:30-14:45) = 12 fragments.
    assert len(fragments) == 12
    modalities_seen = {frag.modality for frag in fragments}
    assert modalities_seen == set(TelemetryModality)

    # Verify W1 fragments with boundary events in 14:12Z-14:15Z carry has_overlap_prefix=True.
    w1_logs = next(
        f
        for f in fragments
        if f.modality == TelemetryModality.SERVICE_LOGS and f.fragment_id.endswith("-w1")
    )
    assert w1_logs.has_overlap_prefix is True
    assert any(ev.event_id == "EVT-008" for ev in w1_logs.events)
    assert w1_logs.window_start == datetime(2026, 4, 18, 14, 12, 0, tzinfo=UTC)
    assert w1_logs.window_end == datetime(2026, 4, 18, 14, 30, 0, tzinfo=UTC)

    # Verify W0 fragments never have an overlap prefix.
    w0_fragments = [f for f in fragments if f.fragment_id.endswith("-w0")]
    assert len(w0_fragments) == 4
    assert all(f.has_overlap_prefix is False for f in w0_fragments)


async def test_telemetry_decomposer_zero_overlap_disables_overlap_prefix() -> None:
    request = build_sample_outage_request()
    decomposer = TelemetryDecomposer(window_minutes=15, overlap_minutes=0)

    fragments = await decomposer.run(request.telemetry_bundle)

    assert len(fragments) == 12
    assert all(f.has_overlap_prefix is False for f in fragments)
    # Without overlap, total events across all fragments equals original event count (24).
    assert sum(len(f.events) for f in fragments) == len(request.telemetry_bundle.events)


def test_dpr_rejects_invalid_max_concurrency() -> None:
    async def _noop(x: object) -> object:
        return x

    dummy = _AsyncFnElement("dummy", _noop)
    with pytest.raises(ValueError, match="max_concurrency must be >= 1"):
        DPR(
            decomposer=dummy,  # type: ignore[arg-type]
            processor=dummy,  # type: ignore[arg-type]
            recomposer=dummy,  # type: ignore[arg-type]
            max_concurrency=0,
        )


async def test_dpr_rejects_empty_fragments_from_decomposer() -> None:
    async def _empty(_: str) -> list[str]:
        return []

    async def _proc(item: str) -> str:
        return item

    async def _recomp(items: list[str]) -> str:
        return ",".join(items)

    pipeline = DPR(
        decomposer=_AsyncFnElement("empty_decomposer", _empty),
        processor=_AsyncFnElement("proc", _proc),
        recomposer=_AsyncFnElement("recomp", _recomp),
    )

    with pytest.raises(ValueError, match="zero fragments"):
        await pipeline.run("payload")


async def test_dpr_runs_fragments_in_parallel_and_enforces_max_concurrency() -> None:
    in_flight = 0
    max_in_flight = 0

    async def _decompose(text: str) -> list[str]:
        return text.split(",")

    async def _process(fragment: str) -> str:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        try:
            await asyncio.sleep(0.03)
            return fragment.upper()
        finally:
            in_flight -= 1

    async def _recompose(items: list[str]) -> str:
        return "|".join(items)

    # Bounded to max_concurrency=2 across 6 fragments.
    bounded_dpr = DPR(
        decomposer=_AsyncFnElement("split", _decompose),
        processor=_AsyncFnElement("upper", _process),
        recomposer=_AsyncFnElement("join", _recompose),
        max_concurrency=2,
    )
    output = await bounded_dpr.run("a,b,c,d,e,f")
    assert output == "A|B|C|D|E|F"
    assert max_in_flight == 2

    # Unbounded concurrency runs all 6 fragments simultaneously.
    max_in_flight = 0
    unbounded_dpr = DPR(
        decomposer=_AsyncFnElement("split", _decompose),
        processor=_AsyncFnElement("upper", _process),
        recomposer=_AsyncFnElement("join", _recompose),
        max_concurrency=None,
    )
    output_unbounded = await unbounded_dpr.run("a,b,c,d,e,f")
    assert output_unbounded == "A|B|C|D|E|F"
    assert max_in_flight == 6
