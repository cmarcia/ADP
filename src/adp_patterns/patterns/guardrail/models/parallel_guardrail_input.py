"""Input contract pairing a control payload with a concurrent producer callable."""

from collections.abc import Awaitable, Callable

from pydantic import BaseModel, ConfigDict


class ParallelGuardrailInput[ControlT, PayloadT](BaseModel):
    """Input envelope for ParallelGuardrail decoupling control evaluation from work generation."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    control_input: ControlT
    producer: Callable[[], Awaitable[PayloadT]]
