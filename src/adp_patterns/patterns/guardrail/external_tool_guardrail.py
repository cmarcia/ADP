"""External tool guardrail validating arguments before crossing a side-effecting tool boundary."""

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.guardrail import DEFAULT_GENERIC_BLOCK_MESSAGE, Guardrail
from adp_patterns.patterns.guardrail.models import (
    GuardrailBoundary,
    GuardrailEvaluation,
    GuardrailOutcome,
)


class ExternalToolGuardrail[ToolInputT, ToolOutputT](
    Guardrail[ToolInputT, ToolOutputT],
    Element[ToolInputT, GuardrailOutcome[ToolOutputT]],
):
    """Wraps a side-effecting tool and guarantees the tool is never invoked on a policy block."""

    def __init__(
        self,
        name: str,
        evaluator: Element[ToolInputT, GuardrailEvaluation],
        tool: Element[ToolInputT, ToolOutputT],
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.EXTERNAL_TOOL,
        generic_block_message: str = DEFAULT_GENERIC_BLOCK_MESSAGE,
    ) -> None:
        super().__init__(
            name=name,
            evaluator=evaluator,
            boundary=boundary,
            generic_block_message=generic_block_message,
        )
        self.tool = tool

    @property
    def variant(self) -> str:
        """Return variant name."""
        return "external_tool"

    async def run(self, input_data: ToolInputT) -> GuardrailOutcome[ToolOutputT]:
        """Validate tool arguments first; invoke the wrapped tool only if evaluation passes."""
        evaluation = await self.evaluate(input_data)
        if not evaluation.passed:
            return self._build_outcome(evaluation, payload=None)

        tool_output = await self.tool.run(input_data)
        return self._build_outcome(evaluation, payload=tool_output)
