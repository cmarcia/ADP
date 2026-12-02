"""Domain exception raised when a router selector emits an unmapped route key."""

from collections.abc import Sequence

from adp_patterns.core.errors import ADPError


class UnknownRouteError(ADPError):
    """Raised when no registered route matches the selector output and no fallback is set."""

    def __init__(
        self,
        message: str,
        *,
        requested_key: str,
        available_keys: Sequence[str] = (),
    ) -> None:
        super().__init__(message)
        self.requested_key = requested_key
        self.available_keys: tuple[str, ...] = tuple(available_keys)
