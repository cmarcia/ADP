"""Unit tests for MockLLMClient and IntelligentElement."""

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from adp_patterns.core import (
    IntelligentElement,
    LLMClientError,
    LLMRequest,
    MockLLMClient,
    MockRule,
    StructuredOutputError,
)


class SamplePayload(BaseModel):
    """Test schema for structured output validation."""

    model_config = ConfigDict(frozen=True)

    status: str
    count: int


async def test_mock_client_matches_task_tag_and_records_calls() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(task_tag="alpha", response_text="alpha-out"),
            MockRule(task_tag="beta", prompt_contains="special", response_text="beta-special"),
        )
    )

    resp_a = await client.generate(LLMRequest(prompt="hello", task_tag="alpha"))
    resp_b = await client.generate(LLMRequest(prompt="very special", task_tag="beta"))

    assert resp_a.text == "alpha-out"
    assert resp_b.text == "beta-special"
    assert resp_a.provider == "mock"
    assert len(client.calls) == 2
    assert client.calls[0].task_tag == "alpha"


async def test_mock_client_raises_on_unmatched_request() -> None:
    client = MockLLMClient(rules=(MockRule(task_tag="alpha", response_text="ok"),))

    with pytest.raises(LLMClientError):
        await client.generate(LLMRequest(prompt="hello", task_tag="unknown"))


async def test_mock_client_generate_structured_validates_schema() -> None:
    client = MockLLMClient(
        rules=(MockRule(task_tag="struct", response_text='{"status": "ok", "count": 3}'),)
    )

    parsed, response = await client.generate_structured(
        LLMRequest(prompt="extract", task_tag="struct"),
        SamplePayload,
    )

    assert parsed == SamplePayload(status="ok", count=3)
    assert response.usage.total_tokens > 0


async def test_mock_client_generate_structured_raises_on_invalid_json() -> None:
    client = MockLLMClient(
        rules=(MockRule(task_tag="bad_json", response_text="not-json"),)
    )

    with pytest.raises(StructuredOutputError):
        await client.generate_structured(
            LLMRequest(prompt="extract", task_tag="bad_json"),
            SamplePayload,
        )


async def test_intelligent_element_supports_structured_and_text_modes() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(task_tag="ie_struct", response_text='{"status": "ready", "count": 7}'),
            MockRule(task_tag="ie_text", response_text="  hello world  "),
        )
    )

    structured_el: IntelligentElement[str, SamplePayload] = IntelligentElement(
        name="structured_ie",
        llm_client=client,
        system_instruction="Extract JSON.",
        prompt_builder=lambda text: f"Input: {text}",
        response_schema=SamplePayload,
        task_tag="ie_struct",
    )
    text_el: IntelligentElement[str, str] = IntelligentElement(
        name="text_ie",
        llm_client=client,
        system_instruction="Respond cleanly.",
        prompt_builder=lambda text: text,
        output_parser=str.strip,
        task_tag="ie_text",
    )

    parsed = await structured_el.run("payload")
    cleaned = await text_el.run("greet")

    assert parsed == SamplePayload(status="ready", count=7)
    assert cleaned == "hello world"


def test_mock_rule_validation_requires_response_source() -> None:
    with pytest.raises(ValidationError):
        MockRule(task_tag="empty")

    with pytest.raises(ValidationError):
        MockRule(task_tag="empty_tuple", responses=())


async def test_mock_client_sequential_responses_clamp_at_last() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(
                task_tag="resample",
                responses=("trial-1", "trial-2", "trial-3"),
            ),
        )
    )

    outputs = [
        (await client.generate(LLMRequest(prompt="same", task_tag="resample"))).text
        for _ in range(5)
    ]

    assert outputs == ["trial-1", "trial-2", "trial-3", "trial-3", "trial-3"]


async def test_mock_client_sequential_responses_cycle_when_enabled() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(
                task_tag="cycle",
                responses=("first", "second"),
                cycle_responses=True,
            ),
        )
    )

    outputs = [
        (await client.generate(LLMRequest(prompt="same", task_tag="cycle"))).text
        for _ in range(5)
    ]

    assert outputs == ["first", "second", "first", "second", "first"]


async def test_mock_client_tracks_hit_counts_independently_per_rule() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(task_tag="a", responses=("a1", "a2")),
            MockRule(task_tag="b", responses=("b1", "b2")),
        )
    )

    r1 = (await client.generate(LLMRequest(prompt="p", task_tag="a"))).text
    r2 = (await client.generate(LLMRequest(prompt="p", task_tag="b"))).text
    r3 = (await client.generate(LLMRequest(prompt="p", task_tag="a"))).text
    r4 = (await client.generate(LLMRequest(prompt="p", task_tag="b"))).text

    assert (r1, r2, r3, r4) == ("a1", "b1", "a2", "b2")
