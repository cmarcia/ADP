"""Unit tests for the core single-layer Router element."""

from collections.abc import Awaitable, Callable

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.router import (
    RouteDecision,
    Router,
    UnknownRouteError,
)


class _AsyncFnElement[InputT, OutputT](Element[InputT, OutputT]):
    """Minimal Element adapter wrapping an async callable for unit tests."""

    def __init__(self, name: str, fn: Callable[[InputT], Awaitable[OutputT]]) -> None:
        super().__init__(name=name)
        self._fn = fn

    async def run(self, input_data: InputT) -> OutputT:
        return await self._fn(input_data)


def test_router_validates_constructor_invariants() -> None:
    async def _select(_: str) -> RouteDecision:
        return RouteDecision(target_key="a", confidence=1.0, rationale="fixed")

    async def _echo(x: str) -> str:
        return x

    selector = _AsyncFnElement("sel", _select)
    agent = _AsyncFnElement("agent_a", _echo)

    with pytest.raises(ValueError, match="at least one registered sub-agent"):
        Router(name="empty_router", selector=selector, sub_agents={})

    with pytest.raises(ValueError, match="fallback_key"):
        Router(
            name="bad_fallback_router",
            selector=selector,
            sub_agents={"a": agent},
            fallback_key="nonexistent",
        )


async def test_router_direct_dispatch_preserves_input_and_output_forwarding() -> None:
    received_inputs: list[dict[str, object]] = []
    expected_output = {"status": "approved", "score": 99}

    async def _select(_: dict[str, object]) -> RouteDecision:
        return RouteDecision(
            target_key="pricing",
            confidence=0.95,
            rationale="Discount inquiry",
        )

    async def _pricing(payload: dict[str, object]) -> dict[str, object]:
        received_inputs.append(payload)
        return expected_output

    async def _legal(_: dict[str, object]) -> dict[str, object]:
        raise AssertionError("Legal specialist should not have been invoked.")

    router = Router(
        name="direct_router",
        selector=_AsyncFnElement("selector", _select),
        sub_agents={
            "pricing": _AsyncFnElement("pricing", _pricing),
            "legal": _AsyncFnElement("legal", _legal),
        },
    )

    original_payload: dict[str, object] = {"request_id": "RFP-1", "discount": 0.2}
    result = await router.run(original_payload)

    assert received_inputs == [original_payload]
    assert received_inputs[0] is original_payload
    assert result.output is expected_output
    assert result.resolved_key == "pricing"
    assert result.route_path == ("pricing",)
    assert result.used_fallback is False
    assert result.decision.target_key == "pricing"


async def test_router_uses_fallback_key_when_selector_emits_unknown_route() -> None:
    async def _select(_: str) -> RouteDecision:
        return RouteDecision(
            target_key="unregistered_team",
            confidence=0.4,
            rationale="Unclear domain",
        )

    async def _generalist(text: str) -> str:
        return f"fallback:{text}"

    router = Router(
        name="fallback_router",
        selector=_AsyncFnElement("selector", _select),
        sub_agents={"generalist": _AsyncFnElement("generalist", _generalist)},
        fallback_key="generalist",
    )

    result = await router.run("ambiguous ask")

    assert result.resolved_key == "generalist"
    assert result.route_path == ("generalist",)
    assert result.used_fallback is True
    assert result.decision.target_key == "unregistered_team"
    assert result.output == "fallback:ambiguous ask"


async def test_router_raises_unknown_route_error_without_fallback() -> None:
    async def _select(_: str) -> RouteDecision:
        return RouteDecision(
            target_key="mystery_domain",
            confidence=0.3,
            rationale="Hallucinated key",
        )

    async def _agent(text: str) -> str:
        return text

    router = Router(
        name="strict_router",
        selector=_AsyncFnElement("selector", _select),
        sub_agents={"pricing": _AsyncFnElement("pricing", _agent)},
    )

    with pytest.raises(UnknownRouteError) as exc_info:
        await router.run("some input")

    assert exc_info.value.requested_key == "mystery_domain"
    assert exc_info.value.available_keys == ("pricing",)
