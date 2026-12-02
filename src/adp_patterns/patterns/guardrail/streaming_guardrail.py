"""Streaming guardrail inspecting incremental output chunks with mid-stream retraction."""

from collections.abc import AsyncIterator

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.guardrail import DEFAULT_GENERIC_BLOCK_MESSAGE, Guardrail
from adp_patterns.patterns.guardrail.models import (
    GuardrailBoundary,
    GuardrailEvaluation,
    StreamChunk,
)


class StreamingGuardrail(Guardrail[str, str]):
    """Incremental guardrail for closed-ecosystem UIs supporting live chunk retraction."""

    def __init__(
        self,
        name: str,
        evaluator: Element[str, GuardrailEvaluation],
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.USER_FACING,
        generic_block_message: str = DEFAULT_GENERIC_BLOCK_MESSAGE,
        eval_interval_chunks: int = 1,
    ) -> None:
        if eval_interval_chunks < 1:
            raise ValueError("eval_interval_chunks must be at least 1.")
        super().__init__(
            name=name,
            evaluator=evaluator,
            boundary=boundary,
            generic_block_message=generic_block_message,
        )
        self.eval_interval_chunks = eval_interval_chunks

    @property
    def variant(self) -> str:
        """Return variant name."""
        return "streaming"

    @staticmethod
    async def _close_source(source: AsyncIterator[str]) -> None:
        """Close upstream async generator if it exposes an async aclose() hook."""
        aclose = getattr(source, "aclose", None)
        if callable(aclose):
            await aclose()

    async def stream(self, source: AsyncIterator[str]) -> AsyncIterator[StreamChunk]:
        """Yield safe StreamChunks live; close source and emit a retracted chunk on violation."""
        accumulated_parts: list[str] = []
        chunk_index = 0
        chunks_since_eval = 0
        unverified_since_last_eval = False

        try:
            async for text in source:
                accumulated_parts.append(text)
                chunks_since_eval += 1
                unverified_since_last_eval = True

                if chunks_since_eval >= self.eval_interval_chunks:
                    evaluation = await self.evaluate("".join(accumulated_parts))
                    chunks_since_eval = 0
                    unverified_since_last_eval = False

                    if not evaluation.passed:
                        outcome = self._build_outcome(evaluation, payload=None)
                        await self._close_source(source)
                        yield StreamChunk(
                            index=chunk_index,
                            text="",
                            retracted=True,
                            replacement_message=outcome.feedback,
                        )
                        return

                yield StreamChunk(
                    index=chunk_index,
                    text=text,
                    retracted=False,
                )
                chunk_index += 1

            if unverified_since_last_eval and accumulated_parts:
                evaluation = await self.evaluate("".join(accumulated_parts))
                if not evaluation.passed:
                    outcome = self._build_outcome(evaluation, payload=None)
                    yield StreamChunk(
                        index=chunk_index,
                        text="",
                        retracted=True,
                        replacement_message=outcome.feedback,
                    )
        finally:
            await self._close_source(source)
