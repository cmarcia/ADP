"""Canonical single-layer Router element (Chapter 9)."""

from collections.abc import Mapping

from adp_patterns.core.element import Element
from adp_patterns.patterns.router.models.route_decision import RouteDecision
from adp_patterns.patterns.router.models.routed_response import RoutedResponse
from adp_patterns.patterns.router.unknown_route_error import UnknownRouteError


class Router[InputT, OutputT](Element[InputT, RoutedResponse[OutputT]]):
    """Classifies InputT via selector and dispatches unmodified to one sub-agent."""

    def __init__(
        self,
        name: str,
        selector: Element[InputT, RouteDecision],
        sub_agents: Mapping[str, Element[InputT, OutputT]],
        *,
        fallback_key: str | None = None,
    ) -> None:
        super().__init__(name=name)
        if not sub_agents:
            raise ValueError("Router requires at least one registered sub-agent.")
        if fallback_key is not None and fallback_key not in sub_agents:
            raise ValueError(
                f"fallback_key {fallback_key!r} must be present in sub_agents."
            )
        self.selector = selector
        self._sub_agents: dict[str, Element[InputT, OutputT]] = dict(sub_agents)
        self.fallback_key = fallback_key

    @property
    def available_routes(self) -> tuple[str, ...]:
        """Return the registered route keys."""
        return tuple(self._sub_agents.keys())

    async def run(self, input_data: InputT) -> RoutedResponse[OutputT]:
        """Classify input_data, dispatch to the selected specialist, and return audit trace."""
        decision = await self.selector.run(input_data)

        if decision.target_key in self._sub_agents:
            resolved_key = decision.target_key
            used_fallback = False
        elif self.fallback_key is not None:
            resolved_key = self.fallback_key
            used_fallback = True
        else:
            raise UnknownRouteError(
                f"Router {self.name!r} received unknown route key {decision.target_key!r}.",
                requested_key=decision.target_key,
                available_keys=self.available_routes,
            )

        output = await self._sub_agents[resolved_key].run(input_data)
        return RoutedResponse[OutputT](
            resolved_key=resolved_key,
            route_path=(resolved_key,),
            decision=decision,
            output=output,
            used_fallback=used_fallback,
        )
