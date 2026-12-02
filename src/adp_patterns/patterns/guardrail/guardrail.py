"""Abstract base class centralizing boundary-aware gating semantics for all Guardrail variants."""

from abc import ABC, abstractmethod

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.models import (
    GuardrailBoundary,
    GuardrailEvaluation,
    GuardrailOutcome,
)

DEFAULT_GENERIC_BLOCK_MESSAGE = (
    "This request cannot be completed because it does not meet marketplace policy requirements."
)


class Guardrail[ControlT, PayloadT](ABC):
    """Base gating element enforcing binary pass/block decisions and boundary redaction."""

    def __init__(
        self,
        name: str,
        evaluator: Element[ControlT, GuardrailEvaluation],
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.INTERNAL,
        generic_block_message: str = DEFAULT_GENERIC_BLOCK_MESSAGE,
    ) -> None:
        self.name = name
        self.evaluator = evaluator
        self.boundary = boundary
        self.generic_block_message = generic_block_message

    @property
    @abstractmethod
    def variant(self) -> str:
        """Return the operational variant identifier for telemetry and auditing."""

    async def evaluate(self, control_input: ControlT) -> GuardrailEvaluation:
        """Delegate policy or invariant evaluation to the configured evaluator element."""
        return await self.evaluator.run(control_input)

    def _build_outcome(
        self,
        evaluation: GuardrailEvaluation,
        payload: PayloadT | None,
        *,
        producer_cancelled: bool = False,
    ) -> GuardrailOutcome[PayloadT]:
        """Construct a GuardrailOutcome enforcing strict payload halting and boundary redaction."""
        if evaluation.passed:
            return GuardrailOutcome[PayloadT](
                passed=True,
                boundary=self.boundary,
                payload=payload,
                feedback="",
                violated_policies=(),
                producer_cancelled=False,
            )

        if self.boundary is GuardrailBoundary.USER_FACING:
            feedback = self.generic_block_message
            violated_policies: tuple[str, ...] = ()
        else:
            feedback = evaluation.internal_reason or self.generic_block_message
            violated_policies = evaluation.violated_policies

        return GuardrailOutcome[PayloadT](
            passed=False,
            boundary=self.boundary,
            payload=None,
            feedback=feedback,
            violated_policies=violated_policies,
            producer_cancelled=producer_cancelled,
        )
