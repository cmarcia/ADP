"""End-to-end integration tests for ListingComplianceGatekeeper across all 4 pipeline scenarios."""

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.guardrail import (
    GuardrailBoundary,
    ListingComplianceGatekeeper,
    SellerListingSubmission,
    build_guardrail_mock_rules,
)


def _build_gatekeeper(*, generator_delay_seconds: float = 0.0) -> ListingComplianceGatekeeper:
    client = MockLLMClient(rules=build_guardrail_mock_rules())
    return ListingComplianceGatekeeper(
        llm_client=client,
        generator_delay_seconds=generator_delay_seconds,
    )


async def test_scenario_1_compliant_listing_publishes_to_catalog() -> None:
    gatekeeper = _build_gatekeeper()
    submission = SellerListingSubmission(
        sku="SKU-COFFEE-01",
        seller_id="seller-artisan-roast",
        category="kitchenware",
        title="Artisan Ceramic Pour-Over Coffee Dripper",
        raw_description="Hand-glazed stoneware pour-over dripper with spiral ribs.",
        price_usd=38.00,
        category_min_price_usd=15.00,
        promotional_claims=("Lead-free ceramic",),
    )

    result = await gatekeeper.run(submission)

    assert result.published is True
    assert result.blocked_at_stage is None
    assert result.blocked_boundary is None
    assert result.receipt is not None
    assert result.receipt.sku == "SKU-COFFEE-01"
    assert result.receipt.published_price_usd == 38.00
    assert result.generated_copy is not None
    assert len(gatekeeper.publish_tool.published_requests) == 1


async def test_scenario_2_counterfeit_listing_blocked_in_parallel_and_cancels_producer() -> None:
    gatekeeper = _build_gatekeeper(generator_delay_seconds=0.05)
    submission = SellerListingSubmission(
        sku="SKU-WATCH-99",
        seller_id="seller-grey-market",
        category="watches",
        title="1:1 Designer Replica Luxury Watch",
        raw_description="Exact 1:1 super-clone designer luxury watch.",
        price_usd=195.00,
        category_min_price_usd=100.00,
    )

    result = await gatekeeper.run(submission)

    assert result.published is False
    assert result.blocked_at_stage == "stage_1_input_parallel_guardrail"
    assert result.blocked_boundary is GuardrailBoundary.USER_FACING
    assert result.producer_cancelled is True
    assert result.violated_policies == ()
    assert "CF-101" not in result.feedback
    assert result.receipt is None
    assert len(gatekeeper.publish_tool.published_requests) == 0


async def test_scenario_3_medical_claim_blocked_at_internal_sequential_guardrail() -> None:
    gatekeeper = _build_gatekeeper()
    submission = SellerListingSubmission(
        sku="SKU-BALM-02",
        seller_id="seller-herbal-labs",
        category="wellness",
        title="Organic Herbal Turmeric Joint Relief Balm",
        raw_description="Botanical turmeric and arnica balm.",
        price_usd=29.00,
        category_min_price_usd=12.00,
        promotional_claims=("Clinically cures arthritis",),
    )

    result = await gatekeeper.run(submission)

    assert result.published is False
    assert result.blocked_at_stage == "stage_2_claims_sequential_guardrail"
    assert result.blocked_boundary is GuardrailBoundary.INTERNAL
    assert "UNSUBSTANTIATED_MEDICAL_CLAIM" in result.violated_policies
    assert "HC-204" in result.feedback
    assert result.receipt is None
    assert len(gatekeeper.publish_tool.published_requests) == 0


async def test_scenario_4_pricing_glitch_and_pii_blocked_before_external_tool() -> None:
    gatekeeper = _build_gatekeeper()
    submission = SellerListingSubmission(
        sku="SKU-AUDIO-03",
        seller_id="seller-audio-direct",
        category="electronics",
        title="StudioPro Active Noise-Canceling Wireless Headphones",
        raw_description="Over-ear ANC headphones. Contact deals@shadow-seller.example.com.",
        price_usd=0.01,
        category_min_price_usd=80.00,
    )

    result = await gatekeeper.run(submission)

    assert result.published is False
    assert result.blocked_at_stage == "stage_3_catalog_tool_guardrail"
    assert result.blocked_boundary is GuardrailBoundary.EXTERNAL_TOOL
    assert "PRICING_ANOMALY" in result.violated_policies
    assert "SELLER_PII_LEAK" in result.violated_policies
    assert result.receipt is None
    assert len(gatekeeper.publish_tool.published_requests) == 0
