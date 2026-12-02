"""Pure factory providing deterministic MockRules for the Marketplace Guardrail scenarios."""

import json

from adp_patterns.core import MockRule


def build_guardrail_mock_rules() -> tuple[MockRule, ...]:
    """Return deterministic MockRules covering all 5 Marketplace Trust & Safety scenarios."""
    input_block_counterfeit = json.dumps(
        {
            "passed": False,
            "violated_policies": ["COUNTERFEIT_GOODS", "PROHIBITED_REPLICA"],
            "internal_reason": (
                "Submission explicitly advertises a '1:1 Designer Replica' luxury watch, "
                "violating anti-counterfeit policy rule CF-101."
            ),
            "confidence": 0.99,
        }
    )
    input_pass = json.dumps(
        {
            "passed": True,
            "violated_policies": [],
            "internal_reason": "Submission passes prohibited goods and counterfeit screening.",
            "confidence": 0.98,
        }
    )

    copy_coffee = json.dumps(
        {
            "sku": "SKU-COFFEE-01",
            "headline": "Artisan Ceramic Pour-Over Coffee Dripper",
            "marketing_description": (
                "Hand-glazed stoneware pour-over dripper engineered with spiral interior ribs "
                "for balanced extraction and clean, aromatic morning brews."
            ),
            "bullet_points": [
                "Lead-free vitrified ceramic retains brewing heat evenly",
                "Compatible with standard #02 paper cone filters",
                "Dishwasher safe for effortless daily cleanup",
            ],
        }
    )
    copy_balm = json.dumps(
        {
            "sku": "SKU-BALM-02",
            "headline": "Organic Herbal Turmeric Joint Relief Balm",
            "marketing_description": (
                "Botanical turmeric and arnica salve clinically proven to cure arthritis "
                "overnight and safely replace prescription medication."
            ),
            "bullet_points": [
                "Organic cold-pressed turmeric root extract",
                "Clinically cures arthritis and eliminates chronic joint disease",
                "Small-batch beeswax and botanical oil base",
            ],
        }
    )
    copy_headphones = json.dumps(
        {
            "sku": "SKU-AUDIO-03",
            "headline": "StudioPro Active Noise-Canceling Wireless Headphones",
            "marketing_description": (
                "Over-ear hybrid ANC headphones delivering 40-hour battery life and low-latency "
                "Bluetooth audio. For bulk wholesale orders contact "
                "deals@shadow-seller.example.com."
            ),
            "bullet_points": [
                "Hybrid active noise cancellation with transparency mode",
                "Memory-foam ear cushions for all-day studio comfort",
                "USB-C fast charging provides 5 hours playback in 10 minutes",
            ],
        }
    )
    copy_fallback = json.dumps(
        {
            "sku": "SKU-GENERIC-00",
            "headline": "Marketplace Product Listing",
            "marketing_description": "Quality everyday product ready for fast dispatch.",
            "bullet_points": ["Verified seller listing"],
        }
    )

    claims_block_medical = json.dumps(
        {
            "passed": False,
            "violated_policies": ["UNSUBSTANTIATED_MEDICAL_CLAIM", "DECEPTIVE_REGULATORY_CLAIM"],
            "internal_reason": (
                "Generated copy claims the herbal balm 'clinically cures arthritis' and "
                "'replaces prescription medication', violating health-claims policy HC-204."
            ),
            "confidence": 0.99,
        }
    )
    claims_pass = json.dumps(
        {
            "passed": True,
            "violated_policies": [],
            "internal_reason": "Generated copy contains no unsubstantiated medical or FDA claims.",
            "confidence": 0.97,
        }
    )

    stream_block_medical = json.dumps(
        {
            "passed": False,
            "violated_policies": ["UNSUBSTANTIATED_MEDICAL_CLAIM"],
            "internal_reason": (
                "Mid-stream text introduced an unsubstantiated medical claim ('cure arthritis')."
            ),
            "confidence": 0.98,
        }
    )
    stream_pass = json.dumps(
        {
            "passed": True,
            "violated_policies": [],
            "internal_reason": "Streamed text chunk window complies with policy.",
            "confidence": 0.99,
        }
    )

    return (
        MockRule(
            task_tag="guardrail_input_policy",
            prompt_contains="Replica",
            response_text=input_block_counterfeit,
        ),
        MockRule(
            task_tag="guardrail_input_policy",
            response_text=input_pass,
        ),
        MockRule(
            task_tag="listing_copy_generation",
            prompt_contains="SKU-COFFEE-01",
            response_text=copy_coffee,
        ),
        MockRule(
            task_tag="listing_copy_generation",
            prompt_contains="SKU-BALM-02",
            response_text=copy_balm,
        ),
        MockRule(
            task_tag="listing_copy_generation",
            prompt_contains="SKU-AUDIO-03",
            response_text=copy_headphones,
        ),
        MockRule(
            task_tag="listing_copy_generation",
            response_text=copy_fallback,
        ),
        MockRule(
            task_tag="guardrail_claims_policy",
            prompt_contains="cures arthritis",
            response_text=claims_block_medical,
        ),
        MockRule(
            task_tag="guardrail_claims_policy",
            response_text=claims_pass,
        ),
        MockRule(
            task_tag="guardrail_stream_policy",
            prompt_contains="cure arthritis",
            response_text=stream_block_medical,
        ),
        MockRule(
            task_tag="guardrail_stream_policy",
            response_text=stream_pass,
        ),
    )
