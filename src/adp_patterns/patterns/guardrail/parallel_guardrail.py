"""Parallel guardrail running policy evaluation concurrently with payload production."""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.guardrail import DEFAULT_GENERIC_BLOCK_MESSAGE, Guardrail
from adp_patterns.patterns.guardrail.models import (
    GuardrailBoundary,
    GuardrailEvaluation,
    GuardrailOutcome,
    ParallelGuardrailInput,
)


class ParallelGuardrail[ControlT, PayloadT](
    Guardrail[ControlT, PayloadT],
    Element[ParallelGuardrailInput[ControlT, PayloadT], GuardrailOutcome[PayloadT]],
):
    """Guardrail that evaluates control_input concurrently with a producer coroutine.

    If the evaluator rejects first, the producer task is cancelled immediately to save
    compute and latency, and producer_cancelled is recorded as True on the outcome.
    """

    def __init__(
        self,
        name: str,
        evaluator: Element[ControlT, GuardrailEvaluation],
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.USER_FACING,
        generic_block_message: str = DEFAULT_GENERIC_BLOCK_MESSAGE,
    ) -> None:
        super().__init__(
            name=name,
            evaluator=evaluator,
            boundary=boundary,
            generic_block_message=generic_block_message,
        )

    @property
    def variant(self) -> str:
        """Return variant name."""
        return "parallel"

    @staticmethod
    async def _run_producer(producer: Callable[[], Awaitable[PayloadT]]) -> PayloadT:
        """Await the producer callable inside an asyncio.Task."""
        return await producer()

    async def run(
        self,
        input_data: ParallelGuardrailInput[ControlT, PayloadT],
    ) -> GuardrailOutcome[PayloadT]:
        """Execute evaluator and producer concurrently, cancelling producer on early block."""
        eval_task: asyncio.Task[GuardrailEvaluation] = asyncio.create_task(
            self.evaluate(input_data.control_input)
        )
        prod_task: asyncio.Task[PayloadT] = asyncio.create_task(
            self._run_producer(input_data.producer)
        )

        try:
            done, _pending = await asyncio.wait(
                {eval_task, prod_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            if eval_task in done:
                evaluation = eval_task.result()
                if not evaluation.passed:
                    producer_cancelled = False
                    if not prod_task.done():
                        prod_task.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await prod_task
                        producer_cancelled = True
                    else:
                        with contextlib.suppress(Exception, asyncio.CancelledError):
                            await prod_task
                    return self._build_outcome(
                        evaluation,
                        payload=None,
                        producer_cancelled=producer_cancelled,
                    )

                payload = await prod_task
                return self._build_outcome(
                    evaluation,
                    payload=payload,
                    producer_cancelled=False,
                )

            # Producer completed first; wait for the policy verdict before releasing payload.
            evaluation = await eval_task
            if not evaluation.passed:
                with contextlib.suppress(Exception, asyncio.CancelledError):
                    await prod_task
                return self._build_outcome(
                    evaluation,
                    payload=None,
                    producer_cancelled=False,
                )

            payload = await prod_task
            return self._build_outcome(
                evaluation,
                payload=payload,
                producer_cancelled=False,
            )
        except BaseException:
            for task in (eval_task, prod_task):
                if not task.done():
                    task.cancel()
            for task in (eval_task, prod_task):
                with contextlib.suppress(Exception, asyncio.CancelledError):
                    await task
            raise
