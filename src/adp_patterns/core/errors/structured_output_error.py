"""Exception raised when structured LLM output fails schema validation."""

from adp_patterns.core.errors.adp_error import ADPError


class StructuredOutputError(ADPError):
    """Raised when an LLM response cannot be parsed into the expected Pydantic schema."""
