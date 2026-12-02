"""Domain exception raised when a ProximityRouter detects a peer routing cycle."""

from collections.abc import Sequence

from adp_patterns.core.errors import ADPError


class RoutingCycleError(ADPError):
    """Raised when a peer handoff targets a node already present in envelope.visited."""

    def __init__(
        self,
        message: str,
        *,
        target_node: str,
        visited: Sequence[str] = (),
    ) -> None:
        super().__init__(message)
        self.target_node = target_node
        self.visited: tuple[str, ...] = tuple(visited)
