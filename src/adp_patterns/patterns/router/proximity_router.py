"""Decentralized peer-to-peer ProximityRouter with cycle and TTL guards (Chapter 9)."""

from collections.abc import Mapping

from adp_patterns.core.element import Element
from adp_patterns.patterns.router.models.proximity_envelope import ProximityEnvelope
from adp_patterns.patterns.router.models.proximity_route_result import ProximityRouteResult
from adp_patterns.patterns.router.models.route_decision import RouteDecision
from adp_patterns.patterns.router.routing_cycle_error import RoutingCycleError
from adp_patterns.patterns.router.routing_ttl_exceeded_error import (
    RoutingTTLExceededError,
)
from adp_patterns.patterns.router.unknown_route_error import UnknownRouteError


class ProximityRouter[InputT, OutputT](
    Element[ProximityEnvelope[InputT], ProximityRouteResult[OutputT]]
):
    """Decentralized peer routing node that handles locally or defers to a neighbor."""

    def __init__(
        self,
        name: str,
        node_key: str,
        selector: Element[InputT, RouteDecision],
        local_agent: Element[InputT, OutputT],
        neighbors: Mapping[str, "ProximityRouter[InputT, OutputT]"] | None = None,
    ) -> None:
        super().__init__(name=name)
        self.node_key = node_key
        self.selector = selector
        self.local_agent = local_agent
        self._neighbors: dict[str, ProximityRouter[InputT, OutputT]] = (
            dict(neighbors) if neighbors is not None else {}
        )

    @property
    def neighbor_keys(self) -> tuple[str, ...]:
        """Return the keys of directly linked neighbor peers."""
        return tuple(self._neighbors.keys())

    def add_neighbor(
        self,
        neighbor: "ProximityRouter[InputT, OutputT]",
        *,
        bidirectional: bool = True,
    ) -> None:
        """Link a neighbor peer node, optionally registering the reverse edge."""
        if neighbor.node_key == self.node_key:
            raise ValueError(f"ProximityRouter {self.node_key!r} cannot add itself as a neighbor.")
        self._neighbors[neighbor.node_key] = neighbor
        if bidirectional:
            neighbor._neighbors[self.node_key] = self

    async def run(
        self,
        input_data: ProximityEnvelope[InputT],
    ) -> ProximityRouteResult[OutputT]:
        """Handle locally if selected, or defer to a peer while enforcing cycle and TTL guards."""
        if self.node_key in input_data.visited:
            raise RoutingCycleError(
                f"Routing cycle detected: node {self.node_key!r} was already visited.",
                target_node=self.node_key,
                visited=input_data.visited,
            )

        updated_visited = (*input_data.visited, self.node_key)
        decision = await self.selector.run(input_data.payload)

        if decision.target_key == self.node_key:
            output = await self.local_agent.run(input_data.payload)
            return ProximityRouteResult[OutputT](
                handled_by=self.node_key,
                hop_trace=updated_visited,
                remaining_ttl=input_data.ttl,
                output=output,
            )

        target_key = decision.target_key
        if target_key in updated_visited:
            raise RoutingCycleError(
                f"Routing cycle detected: deferral from {self.node_key!r} to "
                f"already-visited peer {target_key!r}.",
                target_node=target_key,
                visited=updated_visited,
            )

        if target_key not in self._neighbors:
            raise UnknownRouteError(
                f"ProximityRouter {self.node_key!r} cannot defer to unknown peer {target_key!r}.",
                requested_key=target_key,
                available_keys=(self.node_key, *self.neighbor_keys),
            )

        if input_data.ttl <= 0:
            raise RoutingTTLExceededError(
                f"TTL hop budget exhausted at node {self.node_key!r} while deferring "
                f"to {target_key!r}.",
                node_key=self.node_key,
                target_node=target_key,
                visited=updated_visited,
            )

        next_envelope = ProximityEnvelope[InputT](
            payload=input_data.payload,
            visited=updated_visited,
            ttl=input_data.ttl - 1,
        )
        return await self._neighbors[target_key].run(next_envelope)
