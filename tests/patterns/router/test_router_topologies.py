"""Unit tests for MultiLayeredRouter, EnsembleRouter, and ProximityRouter topologies."""

import asyncio
from collections.abc import Awaitable, Callable, Sequence

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.router import (
    EnsembleRouter,
    MultiLayeredRouter,
    ProximityEnvelope,
    ProximityRouter,
    RankedRouteDecision,
    RouteDecision,
    RoutingCycleError,
    RoutingTTLExceededError,
    SpecialistDispatchResult,
    UnknownRouteError,
)


class _AsyncFnElement[InputT, OutputT](Element[InputT, OutputT]):
    """Minimal Element adapter wrapping an async callable for unit tests."""

    def __init__(self, name: str, fn: Callable[[InputT], Awaitable[OutputT]]) -> None:
        super().__init__(name=name)
        self._fn = fn

    async def run(self, input_data: InputT) -> OutputT:
        return await self._fn(input_data)


# --- MultiLayeredRouter Tests ---


async def test_multi_layered_router_accumulates_recursive_route_path() -> None:
    async def _l1_select(_: str) -> RouteDecision:
        return RouteDecision(target_key="commercial", confidence=0.95, rationale="L1")

    async def _l2_select(_: str) -> RouteDecision:
        return RouteDecision(target_key="pricing_desk", confidence=0.98, rationale="L2")

    async def _pricing(payload: str) -> str:
        return f"priced:{payload}"

    commercial_router = MultiLayeredRouter(
        name="commercial_router",
        selector=_AsyncFnElement("l2_sel", _l2_select),
        routes={"pricing_desk": _AsyncFnElement("pricing", _pricing)},
    )
    root_router = MultiLayeredRouter(
        name="root_router",
        selector=_AsyncFnElement("l1_sel", _l1_select),
        routes={"commercial": commercial_router},
    )

    result = await root_router.run("3yr-ramp")

    assert result.resolved_key == "pricing_desk"
    assert result.route_path == ("commercial", "pricing_desk")
    assert result.used_fallback is False
    assert result.output == "priced:3yr-ramp"


async def test_multi_layered_router_propagates_fallback_flag() -> None:
    async def _l1_select(_: str) -> RouteDecision:
        return RouteDecision(target_key="unknown_branch", confidence=0.2, rationale="miss")

    async def _l2_select(_: str) -> RouteDecision:
        return RouteDecision(target_key="pricing_desk", confidence=0.9, rationale="hit")

    async def _pricing(payload: str) -> str:
        return f"leaf:{payload}"

    commercial_router = MultiLayeredRouter(
        name="commercial_router",
        selector=_AsyncFnElement("l2_sel", _l2_select),
        routes={"pricing_desk": _AsyncFnElement("pricing", _pricing)},
    )
    root_router = MultiLayeredRouter(
        name="root_router",
        selector=_AsyncFnElement("l1_sel", _l1_select),
        routes={"commercial": commercial_router},
        fallback_key="commercial",
    )

    result = await root_router.run("unclear")

    assert result.route_path == ("commercial", "pricing_desk")
    assert result.used_fallback is True
    assert result.output == "leaf:unclear"


# --- EnsembleRouter Tests ---


def test_ensemble_router_rejects_invalid_top_k() -> None:
    async def _rank(_: str) -> RankedRouteDecision:
        return RankedRouteDecision(ranked_keys=("a",), rationale="r")

    async def _agent(x: str) -> str:
        return x

    async def _reconcile(items: Sequence[SpecialistDispatchResult[str]]) -> str:
        return ",".join(i.output for i in items)

    with pytest.raises(ValueError, match="top_k >= 1"):
        EnsembleRouter(
            name="bad_ensemble",
            selector=_AsyncFnElement("rank", _rank),
            sub_agents={"a": _AsyncFnElement("a", _agent)},
            reconciler=_AsyncFnElement("rec", _reconcile),
            top_k=0,
        )


async def test_ensemble_router_dispatches_top_k_in_parallel_with_deduplication() -> None:
    in_flight = 0
    max_in_flight = 0

    async def _rank(_: str) -> RankedRouteDecision:
        return RankedRouteDecision(
            ranked_keys=("invalid_key", "pricing", "pricing", "legal", "security"),
            confidence_scores={"pricing": 0.9, "legal": 0.85, "security": 0.4},
            rationale="Hybrid commercial + legal request",
        )

    async def _make_worker(label: str, payload: str) -> str:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.02)
        in_flight -= 1
        return f"{label}:{payload}"

    async def _pricing(payload: str) -> str:
        return await _make_worker("pricing", payload)

    async def _legal(payload: str) -> str:
        return await _make_worker("legal", payload)

    async def _security(_: str) -> str:
        raise AssertionError("Rank 3 specialist must not run when top_k=2.")

    async def _reconcile(items: Sequence[SpecialistDispatchResult[str]]) -> str:
        return " | ".join(f"#{item.rank}:{item.output}" for item in items)

    ensemble = EnsembleRouter(
        name="ensemble_router",
        selector=_AsyncFnElement("rank", _rank),
        sub_agents={
            "pricing": _AsyncFnElement("pricing", _pricing),
            "legal": _AsyncFnElement("legal", _legal),
            "security": _AsyncFnElement("security", _security),
        },
        reconciler=_AsyncFnElement("rec", _reconcile),
        top_k=2,
    )

    result = await ensemble.run("hybrid-rfp")

    assert max_in_flight == 2
    assert result.selected_keys == ("pricing", "legal")
    assert [r.rank for r in result.specialist_results] == [1, 2]
    assert result.reconciled_output == "#1:pricing:hybrid-rfp | #2:legal:hybrid-rfp"


async def test_ensemble_router_raises_unknown_route_error_on_zero_valid_matches() -> None:
    async def _rank(_: str) -> RankedRouteDecision:
        return RankedRouteDecision(ranked_keys=("ghost_1", "ghost_2"), rationale="bad")

    async def _agent(x: str) -> str:
        return x

    async def _reconcile(items: Sequence[SpecialistDispatchResult[str]]) -> str:
        return str(len(items))

    ensemble = EnsembleRouter(
        name="ensemble_router",
        selector=_AsyncFnElement("rank", _rank),
        sub_agents={"pricing": _AsyncFnElement("pricing", _agent)},
        reconciler=_AsyncFnElement("rec", _reconcile),
        top_k=2,
    )

    with pytest.raises(UnknownRouteError) as exc_info:
        await ensemble.run("payload")

    assert exc_info.value.available_keys == ("pricing",)


# --- ProximityRouter Tests ---


async def test_proximity_router_local_handling_and_multi_hop_handoff() -> None:
    async def _sel_sa(_: str) -> RouteDecision:
        return RouteDecision(target_key="pricing", confidence=0.8, rationale="defer to pricing")

    async def _sel_pricing(_: str) -> RouteDecision:
        return RouteDecision(target_key="legal", confidence=0.9, rationale="defer to legal")

    async def _sel_legal(_: str) -> RouteDecision:
        return RouteDecision(target_key="legal", confidence=0.99, rationale="handle locally")

    async def _worker(tag: str) -> Callable[[str], Awaitable[str]]:
        async def _run(payload: str) -> str:
            return f"{tag}:{payload}"

        return _run

    sa_node = ProximityRouter(
        name="sa_node",
        node_key="sa",
        selector=_AsyncFnElement("sel_sa", _sel_sa),
        local_agent=_AsyncFnElement("sa_agent", await _worker("sa")),
    )
    pricing_node = ProximityRouter(
        name="pricing_node",
        node_key="pricing",
        selector=_AsyncFnElement("sel_pricing", _sel_pricing),
        local_agent=_AsyncFnElement("pricing_agent", await _worker("pricing")),
    )
    legal_node = ProximityRouter(
        name="legal_node",
        node_key="legal",
        selector=_AsyncFnElement("sel_legal", _sel_legal),
        local_agent=_AsyncFnElement("legal_agent", await _worker("legal")),
    )
    sa_node.add_neighbor(pricing_node, bidirectional=True)
    pricing_node.add_neighbor(legal_node, bidirectional=True)

    # Local handling directly at legal_node (even with ttl=0)
    local_res = await legal_node.run(ProximityEnvelope(payload="msa", visited=(), ttl=0))
    assert local_res.handled_by == "legal"
    assert local_res.hop_trace == ("legal",)
    assert local_res.remaining_ttl == 0
    assert local_res.output == "legal:msa"

    # Multi-hop handoff: sa -> pricing -> legal
    hop_res = await sa_node.run(ProximityEnvelope(payload="sla-indemnity", visited=(), ttl=3))
    assert hop_res.handled_by == "legal"
    assert hop_res.hop_trace == ("sa", "pricing", "legal")
    assert hop_res.remaining_ttl == 1
    assert hop_res.output == "legal:sla-indemnity"


async def test_proximity_router_detects_cycle_and_ttl_and_unknown_neighbor() -> None:
    async def _defer_to_b(_: str) -> RouteDecision:
        return RouteDecision(target_key="node_b", confidence=0.9, rationale="go b")

    async def _defer_to_a(_: str) -> RouteDecision:
        return RouteDecision(target_key="node_a", confidence=0.9, rationale="go a")

    async def _defer_to_unknown(_: str) -> RouteDecision:
        return RouteDecision(target_key="node_z", confidence=0.5, rationale="go z")

    async def _noop(x: str) -> str:
        return x

    node_a = ProximityRouter(
        name="node_a",
        node_key="node_a",
        selector=_AsyncFnElement("sel_a", _defer_to_b),
        local_agent=_AsyncFnElement("agent_a", _noop),
    )
    node_b = ProximityRouter(
        name="node_b",
        node_key="node_b",
        selector=_AsyncFnElement("sel_b", _defer_to_a),
        local_agent=_AsyncFnElement("agent_b", _noop),
    )
    node_a.add_neighbor(node_b, bidirectional=True)

    # Cycle A -> B -> A raises RoutingCycleError
    with pytest.raises(RoutingCycleError) as cycle_exc:
        await node_a.run(ProximityEnvelope(payload="ping-pong", visited=(), ttl=5))
    assert cycle_exc.value.target_node == "node_a"
    assert cycle_exc.value.visited == ("node_a", "node_b")

    # TTL exhausted on deferral raises RoutingTTLExceededError
    with pytest.raises(RoutingTTLExceededError) as ttl_exc:
        await node_a.run(ProximityEnvelope(payload="no-budget", visited=(), ttl=0))
    assert ttl_exc.value.node_key == "node_a"
    assert ttl_exc.value.target_node == "node_b"

    # Unknown neighbor raises UnknownRouteError
    isolated = ProximityRouter(
        name="isolated",
        node_key="isolated",
        selector=_AsyncFnElement("sel_iso", _defer_to_unknown),
        local_agent=_AsyncFnElement("agent_iso", _noop),
    )
    with pytest.raises(UnknownRouteError) as unknown_exc:
        await isolated.run(ProximityEnvelope(payload="lost", visited=(), ttl=2))
    assert unknown_exc.value.requested_key == "node_z"
