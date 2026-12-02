"""Aggregated output envelope returned by EnsembleRouter."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.router.models.ranked_route_decision import RankedRouteDecision
from adp_patterns.patterns.router.models.specialist_dispatch_result import (
    SpecialistDispatchResult,
)


class EnsembleRouteResult[OutputT, ReconciledT](BaseModel):
    """Pairs Top-K parallel specialist outputs with their reconciled synthesis."""

    model_config = ConfigDict(frozen=True)

    decision: RankedRouteDecision
    selected_keys: tuple[str, ...]
    specialist_results: tuple[SpecialistDispatchResult[OutputT], ...]
    reconciled_output: ReconciledT
