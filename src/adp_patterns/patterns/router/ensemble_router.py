"""Top-K parallel EnsembleRouter with downstream synthesis reconciler (Chapter 9)."""

import asyncio
from collections.abc import Mapping, Sequence

from adp_patterns.core.element import Element
from adp_patterns.patterns.router.models.ensemble_route_result import EnsembleRouteResult
from adp_patterns.patterns.router.models.ranked_route_decision import RankedRouteDecision
from adp_patterns.patterns.router.models.specialist_dispatch_result import (
    SpecialistDispatchResult,
)
from adp_patterns.patterns.router.unknown_route_error import UnknownRouteError


class EnsembleRouter[InputT, OutputT, ReconciledT](
    Element[InputT, EnsembleRouteResult[OutputT, ReconciledT]]
):
    """Dispatches InputT concurrently to Top-K ranked specialists and reconciles outputs."""

    def __init__(
        self,
        name: str,
        selector: Element[InputT, RankedRouteDecision],
        sub_agents: Mapping[str, Element[InputT, OutputT]],
        reconciler: Element[Sequence[SpecialistDispatchResult[OutputT]], ReconciledT],
        *,
        top_k: int = 2,
    ) -> None:
        super().__init__(name=name)
        if top_k < 1:
            raise ValueError("EnsembleRouter requires top_k >= 1.")
        if not sub_agents:
            raise ValueError("EnsembleRouter requires at least one registered sub-agent.")
        self.selector = selector
        self._sub_agents: dict[str, Element[InputT, OutputT]] = dict(sub_agents)
        self.reconciler = reconciler
        self.top_k = top_k

    @property
    def available_routes(self) -> tuple[str, ...]:
        """Return the registered specialist route keys."""
        return tuple(self._sub_agents.keys())

    async def run(
        self,
        input_data: InputT,
    ) -> EnsembleRouteResult[OutputT, ReconciledT]:
        """Rank candidates, run Top-K valid specialists concurrently, and reconcile."""
        decision = await self.selector.run(input_data)

        selected_keys: list[str] = []
        seen: set[str] = set()
        for key in decision.ranked_keys:
            if key in self._sub_agents and key not in seen:
                seen.add(key)
                selected_keys.append(key)
                if len(selected_keys) == self.top_k:
                    break

        if not selected_keys:
            raise UnknownRouteError(
                f"EnsembleRouter {self.name!r} found zero valid routes among "
                f"{list(decision.ranked_keys)!r}.",
                requested_key=", ".join(decision.ranked_keys),
                available_keys=self.available_routes,
            )

        outputs = await asyncio.gather(
            *(self._sub_agents[key].run(input_data) for key in selected_keys)
        )
        specialist_results = tuple(
            SpecialistDispatchResult[OutputT](
                route_key=key,
                rank=index,
                output=output,
            )
            for index, (key, output) in enumerate(zip(selected_keys, outputs, strict=True), start=1)
        )

        reconciled_output = await self.reconciler.run(specialist_results)
        return EnsembleRouteResult[OutputT, ReconciledT](
            decision=decision,
            selected_keys=tuple(selected_keys),
            specialist_results=specialist_results,
            reconciled_output=reconciled_output,
        )
