"""LLM-backed listing copy generator producing structured GeneratedListingCopy."""

import asyncio

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.guardrail.models import GeneratedListingCopy, SellerListingSubmission

LISTING_COPY_SYSTEM_INSTRUCTION = (
    "You are an e-commerce merchandising copywriter.\n"
    "Transform the seller's raw product submission into structured catalog copy matching "
    "GeneratedListingCopy (sku, headline, marketing_description, bullet_points).\n"
    "Keep the copy engaging, accurate to the submission details, and concise."
)


def _build_listing_copy_prompt(submission: SellerListingSubmission) -> str:
    claims_text = (
        "; ".join(submission.promotional_claims)
        if submission.promotional_claims
        else "None"
    )
    return (
        f"SKU: {submission.sku}\n"
        f"Category: {submission.category}\n"
        f"Title: {submission.title}\n"
        f"Price USD: {submission.price_usd:.2f}\n"
        f"Raw Description: {submission.raw_description}\n"
        f"Promotional Claims: {claims_text}"
    )


class ListingCopyGenerator(IntelligentElement[SellerListingSubmission, GeneratedListingCopy]):
    """IntelligentElement generating structured marketplace copy with optional latency."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "listing_copy_generator",
        task_tag: str = "listing_copy_generation",
        temperature: float = 0.2,
        simulated_delay_seconds: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=LISTING_COPY_SYSTEM_INSTRUCTION,
            prompt_builder=_build_listing_copy_prompt,
            response_schema=GeneratedListingCopy,
            task_tag=task_tag,
            temperature=temperature,
        )
        self.simulated_delay_seconds = simulated_delay_seconds

    async def run(self, input_data: SellerListingSubmission) -> GeneratedListingCopy:
        """Optionally simulate generation latency before invoking structured LLM generation."""
        if self.simulated_delay_seconds > 0.0:
            await asyncio.sleep(self.simulated_delay_seconds)
        return await super().run(input_data)
