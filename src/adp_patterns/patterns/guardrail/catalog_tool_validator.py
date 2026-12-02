"""Deterministic external-tool validator enforcing pricing floors and seller PII redaction."""

import re

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.models import CatalogPublishRequest, GuardrailEvaluation

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
US_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}(?!\d)"
)
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


class CatalogToolValidator(Element[CatalogPublishRequest, GuardrailEvaluation]):
    """Zero-token deterministic validator guarding the external catalog publish boundary."""

    def __init__(
        self,
        name: str = "catalog_tool_validator",
        *,
        min_absolute_price_usd: float = 0.05,
        min_category_floor_ratio: float = 0.20,
    ) -> None:
        super().__init__(name=name)
        self.min_absolute_price_usd = min_absolute_price_usd
        self.min_category_floor_ratio = min_category_floor_ratio

    async def run(self, input_data: CatalogPublishRequest) -> GuardrailEvaluation:
        """Check pricing bounds and regex PII patterns across all public listing fields."""
        violated_policies: list[str] = []
        reasons: list[str] = []

        min_allowed_price = input_data.category_min_price_usd * self.min_category_floor_ratio
        if (
            input_data.price_usd <= self.min_absolute_price_usd
            or input_data.price_usd < min_allowed_price
        ):
            violated_policies.append("PRICING_ANOMALY")
            reasons.append(
                f"Price ${input_data.price_usd:.2f} violates floor "
                f"(must be > ${self.min_absolute_price_usd:.2f} and >= "
                f"${min_allowed_price:.2f} for category floor "
                f"${input_data.category_min_price_usd:.2f})."
            )

        combined_text = "\n".join(
            (
                input_data.headline,
                input_data.marketing_description,
                *input_data.bullet_points,
            )
        )

        pii_matches: list[str] = []
        if EMAIL_PATTERN.search(combined_text):
            pii_matches.append("email address")
        if US_PHONE_PATTERN.search(combined_text):
            pii_matches.append("phone number")
        if SSN_PATTERN.search(combined_text):
            pii_matches.append("SSN")

        if pii_matches:
            violated_policies.append("SELLER_PII_LEAK")
            reasons.append(
                f"Detected prohibited seller PII in public listing copy: {', '.join(pii_matches)}."
            )

        if violated_policies:
            return GuardrailEvaluation(
                passed=False,
                violated_policies=tuple(violated_policies),
                internal_reason=" ".join(reasons),
                confidence=1.0,
            )

        return GuardrailEvaluation(
            passed=True,
            violated_policies=(),
            internal_reason="Deterministic catalog pricing and PII checks passed.",
            confidence=1.0,
        )
