"""Unit tests for StreamingGuardrail, ExternalToolGuardrail, and CatalogToolValidator."""

from collections.abc import AsyncIterator

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail import (
    CatalogPublishRequest,
    CatalogPublishTool,
    CatalogToolValidator,
    ExternalToolGuardrail,
    GuardrailBoundary,
    GuardrailEvaluation,
    StreamingGuardrail,
)


class KeywordStreamEvaluator(Element[str, GuardrailEvaluation]):
    """Deterministic evaluator flagging forbidden phrases in accumulated stream text."""

    def __init__(self, forbidden_phrase: str) -> None:
        super().__init__(name="keyword_stream_eval")
        self._forbidden_phrase = forbidden_phrase

    async def run(self, input_data: str) -> GuardrailEvaluation:
        if self._forbidden_phrase in input_data:
            return GuardrailEvaluation(
                passed=False,
                violated_policies=("UNSUBSTANTIATED_MEDICAL_CLAIM",),
                internal_reason=f"Forbidden phrase detected: {self._forbidden_phrase}",
            )
        return GuardrailEvaluation(passed=True)


def _sample_publish_request(
    *,
    price_usd: float = 120.00,
    category_min_price_usd: float = 80.00,
    marketing_description: str = "Studio-grade wireless headphones with hybrid ANC.",
    bullet_points: tuple[str, ...] = ("40-hour battery life",),
) -> CatalogPublishRequest:
    return CatalogPublishRequest(
        sku="SKU-AUDIO-03",
        seller_id="seller-audio-direct",
        category="electronics",
        headline="StudioPro Wireless Headphones",
        marketing_description=marketing_description,
        bullet_points=bullet_points,
        price_usd=price_usd,
        category_min_price_usd=category_min_price_usd,
    )


async def test_streaming_guardrail_yields_all_chunks_when_clean() -> None:
    guardrail = StreamingGuardrail(
        name="clean_stream_gate",
        evaluator=KeywordStreamEvaluator("cure arthritis"),
        boundary=GuardrailBoundary.USER_FACING,
        eval_interval_chunks=1,
    )

    async def clean_source() -> AsyncIterator[str]:
        for part in ("Organic ", "botanical ", "balm."):
            yield part

    chunks = [chunk async for chunk in guardrail.stream(clean_source())]

    assert len(chunks) == 3
    assert [c.text for c in chunks] == ["Organic ", "botanical ", "balm."]
    assert all(not c.retracted for c in chunks)


async def test_streaming_guardrail_retracts_mid_stream_and_closes_upstream() -> None:
    upstream_closed = False
    yielded_after_violation = False

    async def violating_source() -> AsyncIterator[str]:
        nonlocal upstream_closed, yielded_after_violation
        try:
            yield "Crafted with organic turmeric "
            yield "for daily comfort. "
            yield "Clinically proven to cure arthritis overnight! "
            yielded_after_violation = True
            yield "This trailing chunk must never be emitted."
        finally:
            upstream_closed = True

    guardrail = StreamingGuardrail(
        name="retracting_stream_gate",
        evaluator=KeywordStreamEvaluator("cure arthritis"),
        boundary=GuardrailBoundary.USER_FACING,
        generic_block_message="Stream retracted due to policy violation.",
        eval_interval_chunks=1,
    )

    chunks = [chunk async for chunk in guardrail.stream(violating_source())]

    assert len(chunks) == 3
    assert chunks[0].retracted is False
    assert chunks[0].text == "Crafted with organic turmeric "
    assert chunks[1].retracted is False
    assert chunks[1].text == "for daily comfort. "
    assert chunks[2].retracted is True
    assert chunks[2].text == ""
    assert chunks[2].replacement_message == "Stream retracted due to policy violation."
    assert upstream_closed is True
    assert yielded_after_violation is False


async def test_streaming_guardrail_evaluates_trailing_chunks_when_interval_gt_1() -> None:
    async def trailing_violation_source() -> AsyncIterator[str]:
        yield "Part one. "
        yield "Part two. "
        yield "Guaranteed to cure arthritis."

    guardrail = StreamingGuardrail(
        name="interval_stream_gate",
        evaluator=KeywordStreamEvaluator("cure arthritis"),
        boundary=GuardrailBoundary.INTERNAL,
        eval_interval_chunks=2,
    )

    chunks = [chunk async for chunk in guardrail.stream(trailing_violation_source())]

    assert chunks[-1].retracted is True
    assert "cure arthritis" in (chunks[-1].replacement_message or "")


def test_streaming_guardrail_rejects_non_positive_interval() -> None:
    with pytest.raises(ValueError):
        StreamingGuardrail(
            name="bad_interval",
            evaluator=KeywordStreamEvaluator("bad"),
            eval_interval_chunks=0,
        )


async def test_external_tool_guardrail_publishes_valid_catalog_request() -> None:
    publish_tool = CatalogPublishTool()
    tool_guardrail = ExternalToolGuardrail(
        name="catalog_tool_gate",
        evaluator=CatalogToolValidator(),
        tool=publish_tool,
        boundary=GuardrailBoundary.EXTERNAL_TOOL,
    )

    outcome = await tool_guardrail.run(_sample_publish_request())

    assert outcome.passed is True
    assert outcome.payload is not None
    assert outcome.payload.sku == "SKU-AUDIO-03"
    assert outcome.payload.published_price_usd == 120.00
    assert len(publish_tool.published_requests) == 1


async def test_external_tool_guardrail_blocks_pricing_glitch_without_invoking_tool() -> None:
    publish_tool = CatalogPublishTool()
    tool_guardrail = ExternalToolGuardrail(
        name="catalog_tool_gate",
        evaluator=CatalogToolValidator(),
        tool=publish_tool,
        boundary=GuardrailBoundary.EXTERNAL_TOOL,
    )

    outcome = await tool_guardrail.run(_sample_publish_request(price_usd=0.01))

    assert outcome.passed is False
    assert outcome.payload is None
    assert "PRICING_ANOMALY" in outcome.violated_policies
    assert len(publish_tool.published_requests) == 0


@pytest.mark.parametrize(
    "pii_text",
    [
        "Email seller directly at deals@shadow-seller.example.com for discounts.",
        "Call our warehouse at (415) 555-0199 before ordering.",
        "Tax verification ID 123-45-6789 included.",
    ],
)
async def test_external_tool_guardrail_blocks_seller_pii_leaks(pii_text: str) -> None:
    publish_tool = CatalogPublishTool()
    tool_guardrail = ExternalToolGuardrail(
        name="catalog_tool_gate",
        evaluator=CatalogToolValidator(),
        tool=publish_tool,
        boundary=GuardrailBoundary.EXTERNAL_TOOL,
    )

    outcome = await tool_guardrail.run(
        _sample_publish_request(marketing_description=pii_text)
    )

    assert outcome.passed is False
    assert outcome.payload is None
    assert "SELLER_PII_LEAK" in outcome.violated_policies
    assert len(publish_tool.published_requests) == 0
