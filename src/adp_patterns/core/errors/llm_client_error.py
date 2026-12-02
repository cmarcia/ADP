"""Exception raised when an LLM client call fails."""

from adp_patterns.core.errors.adp_error import ADPError


class LLMClientError(ADPError):
    """Raised when an underlying LLM provider or mock rule lookup fails."""
