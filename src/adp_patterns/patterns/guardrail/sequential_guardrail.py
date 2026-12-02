"""Sequential (buffered) guardrail where control input and gated payload are identical."""

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.guardrail import DEFAULT_GENERIC_BLOCK_MESSAGE, Guardrail
from adp_patterns.patterns.guardrail.models import (
    GuardrailBoundary,
    GuardrailEvaluation,
    GuardrailOutcome,
)


class SequentialGuardrail[PayloadT](
    Guardrail[PayloadT, PayloadT],
    Element[PayloadT, GuardrailOutcome[PayloadT]],
):
    """Buffered guardrail that evaluates a payload completely before forwarding or halting it."""

    def __init__(
        self,
        name: str,
        evaluator: Element[PayloadT, GuardrailEvaluation],
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.INTERNAL,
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
        return "sequential"

    async def run(self, input_data: PayloadT) -> GuardrailOutcome[PayloadT]:
        """Evaluate input_data and either forward it unchanged or halt transmission."""
        evaluation = await self.evaluate(input_data)
        return self._build_outcome(evaluation, payload=input_data)
