"""Typed response envelope returned by Router and MultiLayeredRouter."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.router.models.route_decision import RouteDecision


class RoutedResponse[OutputT](BaseModel):
    """Audit-traced response pairing a specialist output with its routing path."""

    model_config = ConfigDict(frozen=True)

    resolved_key: str
    route_path: tuple[str, ...]
    decision: RouteDecision
    output: OutputT
    used_fallback: bool = False
