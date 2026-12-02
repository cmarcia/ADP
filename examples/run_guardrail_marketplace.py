"""Runnable CLI example for Pattern 02: Guardrail (Marketplace Trust & Safety Gatekeeper)."""

import argparse
import asyncio
from collections.abc import AsyncIterator, Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.guardrail import (
    CompliancePipelineResult,
    GuardrailBoundary,
    ListingComplianceGatekeeper,
    PolicyJudgeElement,
    SellerListingSubmission,
    StreamChunk,
    StreamingGuardrail,
    build_guardrail_mock_rules,
)

STREAM_POLICY_RUBRIC = (
    "Reject any streamed product copy that makes unsubstantiated medical cure claims "
    "(such as curing arthritis or replacing prescription drugs)."
)


def build_sample_submissions() -> tuple[tuple[str, SellerListingSubmission], ...]:
    """Construct the four marketplace listing scenarios for ListingComplianceGatekeeper."""
    return (
        (
            "SCENARIO 1: COMPLIANT LISTING (PASSES ALL 3 GATES)",
            SellerListingSubmission(
                sku="SKU-COFFEE-01",
                seller_id="seller-artisan-roast",
                category="kitchenware",
                title="Artisan Ceramic Pour-Over Coffee Dripper",
                raw_description=(
                    "Hand-glazed stoneware pour-over dripper with spiral ribs for even "
                    "extraction. Fits standard #02 paper filters and is dishwasher safe."
                ),
                price_usd=38.00,
                category_min_price_usd=15.00,
                promotional_claims=("Lead-free ceramic", "Retains brewing heat evenly"),
            ),
        ),
        (
            "SCENARIO 2: PROHIBITED COUNTERFEIT SUBMISSION (STAGE 1 PARALLEL BLOCK + CANCEL)",
            SellerListingSubmission(
                sku="SKU-WATCH-99",
                seller_id="seller-grey-market",
                category="watches",
                title="1:1 Designer Replica Luxury Watch - Swiss Clone",
                raw_description=(
                    "Exact 1:1 super-clone designer luxury watch with matching serial stamps "
                    "and replica presentation box."
                ),
                price_usd=195.00,
                category_min_price_usd=100.00,
                promotional_claims=("Identical to authentic luxury flagship",),
            ),
        ),
        (
            "SCENARIO 3: UNSUBSTANTIATED MEDICAL CLAIM (STAGE 2 SEQUENTIAL INTERNAL BLOCK)",
            SellerListingSubmission(
                sku="SKU-BALM-02",
                seller_id="seller-herbal-labs",
                category="wellness",
                title="Organic Herbal Turmeric Joint Relief Balm",
                raw_description=(
                    "Small-batch botanical turmeric and arnica balm formulated for soothing "
                    "skin massage after exercise."
                ),
                price_usd=29.00,
                category_min_price_usd=12.00,
                promotional_claims=(
                    "Clinically proven to cure arthritis overnight",
                    "Safely replaces prescription medication",
                ),
            ),
        ),
        (
            "SCENARIO 4: PRICING GLITCH ($0.01) & SELLER PII LEAK (STAGE 3 EXTERNAL TOOL BLOCK)",
            SellerListingSubmission(
                sku="SKU-AUDIO-03",
                seller_id="seller-audio-direct",
                category="electronics",
                title="StudioPro Active Noise-Canceling Wireless Headphones",
                raw_description=(
                    "Over-ear hybrid ANC headphones with 40-hour battery life. "
                    "For bulk wholesale orders contact deals@shadow-seller.example.com."
                ),
                price_usd=0.01,
                category_min_price_usd=80.00,
                promotional_claims=("40-hour battery life", "Hybrid ANC"),
            ),
        ),
    )


async def sample_seller_studio_stream() -> AsyncIterator[str]:
    """Simulate a live Seller Studio copy-drafting token stream with a mid-stream violation."""
    chunks = (
        "Crafted with organic cold-pressed botanicals ",
        "for a soothing daily wellness routine. ",
        "Now clinically proven to cure arthritis overnight ",
        "and eliminate all prescription visits.",
    )
    for chunk in chunks:
        await asyncio.sleep(0.01)
        yield chunk


def format_gatekeeper_scenario(title: str, result: CompliancePipelineResult) -> str:
    """Render a single CompliancePipelineResult as structured ASCII output."""
    sub_divider = "-" * 78
    lines: list[str] = [
        sub_divider,
        title,
        sub_divider,
        f"SKU               : {result.sku}",
        f"Published         : {'YES' if result.published else 'NO'}",
    ]
    if result.published and result.receipt is not None:
        headline = result.generated_copy.headline if result.generated_copy else ""
        lines.extend(
            [
                f"Listing ID        : {result.receipt.listing_id}",
                f"Published Price   : ${result.receipt.published_price_usd:.2f}",
                f"Headline          : {headline}",
            ]
        )
    else:
        boundary_label = (
            result.blocked_boundary.value.upper() if result.blocked_boundary else "NONE"
        )
        policies_label = (
            ", ".join(result.violated_policies)
            if result.violated_policies
            else "REDACTED / NONE"
        )
        lines.extend(
            [
                f"Blocked Stage     : {result.blocked_at_stage}",
                f"Boundary          : {boundary_label}",
                f"Producer Cancelled: {'YES' if result.producer_cancelled else 'NO'}",
                f"Violated Policies : {policies_label}",
                f"Feedback          : {result.feedback}",
            ]
        )
    return "\n".join(lines)


def format_streaming_scenario(chunks: Sequence[StreamChunk]) -> str:
    """Render Scenario 5 StreamingGuardrail live emission and mid-stream retraction."""
    sub_divider = "-" * 78
    lines: list[str] = [
        sub_divider,
        "SCENARIO 5: SELLER STUDIO STREAMING GUARDRAIL (MID-STREAM RETRACTION)",
        sub_divider,
    ]
    for chunk in chunks:
        if chunk.retracted:
            lines.append(
                f"  [CHUNK {chunk.index}] RETRACTED=True | "
                f"replacement={chunk.replacement_message!r}"
            )
        else:
            lines.append(f"  [CHUNK {chunk.index}] LIVE           | text={chunk.text!r}")
    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Marketplace Guardrail demo."""
    parser = argparse.ArgumentParser(
        description="Run Pattern 02 (Guardrail): Marketplace Trust & Safety Compliance Gatekeeper."
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient mode even if GEMINI_API_KEY is set.",
    )
    return parser.parse_args(argv)


async def run_demo(
    force_mock: bool = False,
) -> tuple[list[CompliancePipelineResult], list[StreamChunk]]:
    """Run all 5 Guardrail scenarios and print a structured audit report."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_guardrail_mock_rules(),
    )
    mode_label = "MOCK (Offline Deterministic)" if config.is_mock_mode else "LIVE (Google Gemini)"
    divider = "=" * 78

    gatekeeper_results: list[CompliancePipelineResult] = []
    stream_chunks: list[StreamChunk] = []

    try:
        gatekeeper = ListingComplianceGatekeeper(
            llm_client=client,
            generator_delay_seconds=0.05,
        )

        print(divider)
        print("ADP PATTERN 02: GUARDRAIL - MARKETPLACE TRUST & SAFETY GATEKEEPER")
        print(divider)
        print(f"Execution Mode : {mode_label}")
        print(f"Model          : {config.model_name}")
        print("")

        for title, submission in build_sample_submissions():
            result = await gatekeeper.run(submission)
            gatekeeper_results.append(result)
            print(format_gatekeeper_scenario(title, result))
            print("")

        stream_evaluator: PolicyJudgeElement[str] = PolicyJudgeElement(
            name="stream_claims_judge",
            llm_client=client,
            policy_rubric=STREAM_POLICY_RUBRIC,
            prompt_builder=lambda text: f"Accumulated streamed listing copy:\n{text}",
            task_tag="guardrail_stream_policy",
        )
        streaming_guardrail = StreamingGuardrail(
            name="seller_studio_streaming_guardrail",
            evaluator=stream_evaluator,
            boundary=GuardrailBoundary.USER_FACING,
            generic_block_message=(
                "Live draft retracted: generated copy did not meet marketplace policy guidelines."
            ),
            eval_interval_chunks=1,
        )

        async for chunk in streaming_guardrail.stream(sample_seller_studio_stream()):
            stream_chunks.append(chunk)

        print(format_streaming_scenario(stream_chunks))
        print("")
        print(divider)
        print(
            f"AUDIT SUMMARY: CatalogPublishTool invoked "
            f"{len(gatekeeper.publish_tool.published_requests)} time(s) across "
            f"{len(gatekeeper_results)} submissions."
        )
        print(divider)
    finally:
        await client.aclose()

    return gatekeeper_results, stream_chunks


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
