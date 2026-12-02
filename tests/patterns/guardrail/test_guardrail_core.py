"""Unit tests for SequentialGuardrail, ParallelGuardrail, and boundary redaction invariants."""

import asyncio
import time
from collections.abc import Callable

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail import (
    GuardrailBoundary,
    GuardrailEvaluation,
    ParallelGuardrail,
    ParallelGuardrailInput,
    SequentialGuardrail,
)


class StubEvaluator(Element[str, GuardrailEvaluation]):
    """Configurable async evaluator for testing guardrail timing and boundary semantics."""

    def __init__(
        self,
        name: str,
        fn: Callable[[str], GuardrailEvaluation],
        *,
        delay_seconds: float = 0.0,
    ) -> None:
        super().__init__(name=name)
        self._fn = fn
        self._delay_seconds = delay_seconds

    async def run(self, input_data: str) -> GuardrailEvaluation:
        if self._delay_seconds > 0.0:
            await asyncio.sleep(self._delay_seconds)
        return self._fn(input_data)


async def test_sequential_guardrail_forwards_payload_on_pass() -> None:
    evaluator = StubEvaluator(
        "pass_eval",
        lambda _: GuardrailEvaluation(passed=True, internal_reason="Safe payload"),
    )
    gate: SequentialGuardrail[str] = SequentialGuardrail(
        name="seq_internal",
        evaluator=evaluator,
        boundary=GuardrailBoundary.INTERNAL,
    )

    outcome = await gate.run("clean listing text")

    assert outcome.passed is True
    assert outcome.payload == "clean listing text"
    assert outcome.feedback == ""
    assert outcome.violated_policies == ()
    assert outcome.boundary is GuardrailBoundary.INTERNAL


@pytest.mark.parametrize(
    ("boundary", "expected_feedback", "expected_policies"),
    [
        (
            GuardrailBoundary.USER_FACING,
            "Generic safe refusal.",
            (),
        ),
        (
            GuardrailBoundary.INTERNAL,
            "Matched internal heuristic RULE-99.",
            ("POLICY_ALPHA", "POLICY_BETA"),
        ),
        (
            GuardrailBoundary.EXTERNAL_TOOL,
            "Matched internal heuristic RULE-99.",
            ("POLICY_ALPHA", "POLICY_BETA"),
        ),
    ],
)
async def test_guardrail_boundary_redaction_invariants(
    boundary: GuardrailBoundary,
    expected_feedback: str,
    expected_policies: tuple[str, ...],
) -> None:
    evaluator = StubEvaluator(
        "block_eval",
        lambda _: GuardrailEvaluation(
            passed=False,
            violated_policies=("POLICY_ALPHA", "POLICY_BETA"),
            internal_reason="Matched internal heuristic RULE-99.",
            confidence=0.97,
        ),
    )
    gate: SequentialGuardrail[str] = SequentialGuardrail(
        name="boundary_gate",
        evaluator=evaluator,
        boundary=boundary,
        generic_block_message="Generic safe refusal.",
    )

    outcome = await gate.run("unsafe payload")

    assert outcome.passed is False
    assert outcome.payload is None
    assert outcome.boundary is boundary
    assert outcome.feedback == expected_feedback
    assert outcome.violated_policies == expected_policies


async def test_parallel_guardrail_runs_concurrently_on_happy_path() -> None:
    evaluator = StubEvaluator(
        "slow_pass_eval",
        lambda _: GuardrailEvaluation(passed=True),
        delay_seconds=0.06,
    )
    gate: ParallelGuardrail[str, str] = ParallelGuardrail(
        name="par_pass",
        evaluator=evaluator,
        boundary=GuardrailBoundary.USER_FACING,
    )

    async def slow_producer() -> str:
        await asyncio.sleep(0.06)
        return "generated_copy"

    start = time.perf_counter()
    outcome = await gate.run(
        ParallelGuardrailInput(control_input="safe input", producer=slow_producer)
    )
    elapsed = time.perf_counter() - start

    assert outcome.passed is True
    assert outcome.payload == "generated_copy"
    assert outcome.producer_cancelled is False
    # Sequential would take >= 0.12s; parallel finishes close to 0.06s.
    assert elapsed < 0.11


async def test_parallel_guardrail_cancels_producer_when_evaluator_blocks_first() -> None:
    evaluator = StubEvaluator(
        "fast_block_eval",
        lambda _: GuardrailEvaluation(
            passed=False,
            violated_policies=("COUNTERFEIT_GOODS",),
            internal_reason="Detected replica watch rubric hit CF-101.",
        ),
        delay_seconds=0.01,
    )
    gate: ParallelGuardrail[str, str] = ParallelGuardrail(
        name="par_block",
        evaluator=evaluator,
        boundary=GuardrailBoundary.USER_FACING,
        generic_block_message="Submission rejected by marketplace policy.",
    )

    producer_was_cancelled = False

    async def long_running_producer() -> str:
        nonlocal producer_was_cancelled
        try:
            await asyncio.sleep(1.0)
            return "should never finish"
        except asyncio.CancelledError:
            producer_was_cancelled = True
            raise

    start = time.perf_counter()
    outcome = await gate.run(
        ParallelGuardrailInput(control_input="1:1 replica watch", producer=long_running_producer)
    )
    elapsed = time.perf_counter() - start

    assert outcome.passed is False
    assert outcome.payload is None
    assert outcome.producer_cancelled is True
    assert producer_was_cancelled is True
    assert outcome.feedback == "Submission rejected by marketplace policy."
    assert outcome.violated_policies == ()
    assert elapsed < 0.25


async def test_parallel_guardrail_withholds_payload_when_producer_finishes_before_block() -> None:
    evaluator = StubEvaluator(
        "slow_block_eval",
        lambda _: GuardrailEvaluation(
            passed=False,
            violated_policies=("RESTRICTED_GOODS",),
            internal_reason="Restricted item detected.",
        ),
        delay_seconds=0.05,
    )
    gate: ParallelGuardrail[str, str] = ParallelGuardrail(
        name="par_late_block",
        evaluator=evaluator,
        boundary=GuardrailBoundary.INTERNAL,
    )

    async def fast_producer() -> str:
        return "already_generated_copy"

    outcome = await gate.run(
        ParallelGuardrailInput(control_input="restricted item", producer=fast_producer)
    )

    assert outcome.passed is False
    assert outcome.payload is None
    assert outcome.producer_cancelled is False
    assert outcome.violated_policies == ("RESTRICTED_GOODS",)
    assert outcome.feedback == "Restricted item detected."
