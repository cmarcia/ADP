"""Domain exception raised when a ProximityRouter exhausts its TTL hop budget."""

from collections.abc import Sequence

from adp_patterns.core.errors import ADPError


class RoutingTTLExceededError(ADPError):
    """Raised when a peer deferral is requested with no remaining TTL hop budget."""

    def __init__(
        self,
        message: str,
        *,
        node_key: str,
        target_node: str,
        visited: Sequence[str] = (),
    ) -> None:
        super().__init__(message)
        self.node_key = node_key
        self.target_node = target_node
        self.visited: tuple[str, ...] = tuple(visited)
