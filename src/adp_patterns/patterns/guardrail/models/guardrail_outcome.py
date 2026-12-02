"""Boundary-aware outcome envelope emitted by every Guardrail variant."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.guardrail.models.guardrail_boundary import GuardrailBoundary


class GuardrailOutcome[PayloadT](BaseModel):
    """Immutable pass/block result carrying gated payload or boundary-safe feedback."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    passed: bool
    boundary: GuardrailBoundary
    payload: PayloadT | None = None
    feedback: str = ""
    violated_policies: tuple[str, ...] = ()
    producer_cancelled: bool = False
