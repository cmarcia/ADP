"""Guardrail boundary classification controlling refusal redaction behavior."""

from enum import StrEnum


class GuardrailBoundary(StrEnum):
    """Architectural trust boundary where a guardrail is placed."""

    INTERNAL = "internal"
    EXTERNAL_TOOL = "external_tool"
    USER_FACING = "user_facing"
