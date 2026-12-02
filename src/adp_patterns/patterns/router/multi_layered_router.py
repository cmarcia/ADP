"""Hierarchical Composite MultiLayeredRouter element (Chapter 9)."""

from collections.abc import Mapping

from adp_patterns.core.element import Element
from adp_patterns.patterns.router.models.route_decision import RouteDecision
from adp_patterns.patterns.router.models.routed_response import RoutedResponse
from adp_patterns.patterns.router.router import Router
from adp_patterns.patterns.router.unknown_route_error import UnknownRouteError


class MultiLayeredRouter[InputT, OutputT](Element[InputT, RoutedResponse[OutputT]]):
    """Composite router recursively traversing nested routers and leaf specialists."""

    def __init__(
        self,
        name: str,
        selector: Element[InputT, RouteDecision],
        routes: Mapping[
            str,
            Element[InputT, OutputT]
            | "MultiLayeredRouter[InputT, OutputT]"
            | Router[InputT, OutputT],
        ],
        *,
        fallback_key: str | None = None,
    ) -> None:
        super().__init__(name=name)
        if not routes:
            raise ValueError("MultiLayeredRouter requires at least one registered route.")
        if fallback_key is not None and fallback_key not in routes:
            raise ValueError(
                f"fallback_key {fallback_key!r} must be present in routes."
            )
        self.selector = selector
        self._routes: dict[
            str,
            Element[InputT, OutputT]
            | MultiLayeredRouter[InputT, OutputT]
            | Router[InputT, OutputT],
        ] = dict(routes)
        self.fallback_key = fallback_key

    @property
    def available_routes(self) -> tuple[str, ...]:
        """Return the registered route keys at this hierarchy level."""
        return tuple(self._routes.keys())

    async def run(self, input_data: InputT) -> RoutedResponse[OutputT]:
        """Classify at this layer, recurse into nested routers, and prepend route_path."""
        decision = await self.selector.run(input_data)

        if decision.target_key in self._routes:
            resolved_key = decision.target_key
            used_fallback = False
        elif self.fallback_key is not None:
            resolved_key = self.fallback_key
            used_fallback = True
        else:
            raise UnknownRouteError(
                f"MultiLayeredRouter {self.name!r} received unknown route key "
                f"{decision.target_key!r}.",
                requested_key=decision.target_key,
                available_keys=self.available_routes,
            )

        target = self._routes[resolved_key]
        if isinstance(target, (MultiLayeredRouter, Router)):
            child_response = await target.run(input_data)
            return RoutedResponse[OutputT](
                resolved_key=child_response.resolved_key,
                route_path=(resolved_key, *child_response.route_path),
                decision=child_response.decision,
                output=child_response.output,
                used_fallback=used_fallback or child_response.used_fallback,
            )

        output = await target.run(input_data)
        return RoutedResponse[OutputT](
            resolved_key=resolved_key,
            route_path=(resolved_key,),
            decision=decision,
            output=output,
            used_fallback=used_fallback,
        )
