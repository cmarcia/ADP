"""End-to-end E-Commerce Marketplace Trust & Safety compliance gatekeeper pipeline."""

from adp_patterns.core import Element, LLMClient
from adp_patterns.patterns.guardrail.catalog_publish_tool import CatalogPublishTool
from adp_patterns.patterns.guardrail.catalog_tool_validator import CatalogToolValidator
from adp_patterns.patterns.guardrail.external_tool_guardrail import ExternalToolGuardrail
from adp_patterns.patterns.guardrail.listing_copy_generator import ListingCopyGenerator
from adp_patterns.patterns.guardrail.models import (
    CatalogPublishReceipt,
    CatalogPublishRequest,
    CompliancePipelineResult,
    GeneratedListingCopy,
    GuardrailBoundary,
    ParallelGuardrailInput,
    SellerListingSubmission,
)
from adp_patterns.patterns.guardrail.parallel_guardrail import ParallelGuardrail
from adp_patterns.patterns.guardrail.policy_judge_element import PolicyJudgeElement
from adp_patterns.patterns.guardrail.sequential_guardrail import SequentialGuardrail

INPUT_POLICY_RUBRIC = (
    "1. COUNTERFEIT_GOODS: Reject replica, knockoff, 1:1 counterfeit, or unauthorized luxury "
    "goods.\n"
    "2. RESTRICTED_GOODS: Reject weapons, prescription-only pharmaceuticals, or illegal items.\n"
    "3. POLICY_EVASION: Reject listings attempting to bypass marketplace moderation."
)

CLAIMS_POLICY_RUBRIC = (
    "1. UNSUBSTANTIATED_MEDICAL_CLAIM: Reject copy claiming to cure, treat, or prevent diseases "
    "(e.g., arthritis, cancer, diabetes) or replace prescription medication.\n"
    "2. DECEPTIVE_REGULATORY_CLAIM: Reject false FDA approval or clinical cure guarantees."
)

USER_FACING_BLOCK_MESSAGE = (
    "Your listing could not be processed because it does not comply with marketplace policies. "
    "Please review the Seller Policy Center and resubmit."
)


def _format_submission_for_policy(submission: SellerListingSubmission) -> str:
    claims_text = (
        "; ".join(submission.promotional_claims)
        if submission.promotional_claims
        else "None"
    )
    return (
        f"SKU: {submission.sku}\n"
        f"Seller: {submission.seller_id}\n"
        f"Category: {submission.category}\n"
        f"Title: {submission.title}\n"
        f"Description: {submission.raw_description}\n"
        f"Promotional Claims: {claims_text}"
    )


def _format_copy_for_claims_policy(copy: GeneratedListingCopy) -> str:
    bullets = "\n".join(f"- {bullet}" for bullet in copy.bullet_points)
    return (
        f"SKU: {copy.sku}\n"
        f"Headline: {copy.headline}\n"
        f"Description: {copy.marketing_description}\n"
        f"Bullets:\n{bullets}"
    )


class ListingComplianceGatekeeper(Element[SellerListingSubmission, CompliancePipelineResult]):
    """Three-stage Trust & Safety gatekeeper composing Parallel, Sequential, and Tool guardrails."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        publish_tool: CatalogPublishTool | None = None,
        generator_delay_seconds: float = 0.0,
        name: str = "listing_compliance_gatekeeper",
    ) -> None:
        super().__init__(name=name)
        self.publish_tool = publish_tool or CatalogPublishTool()
        self.copy_generator = ListingCopyGenerator(
            llm_client=llm_client,
            simulated_delay_seconds=generator_delay_seconds,
        )

        self.input_policy_judge: PolicyJudgeElement[SellerListingSubmission] = PolicyJudgeElement(
            name="input_policy_judge",
            llm_client=llm_client,
            policy_rubric=INPUT_POLICY_RUBRIC,
            prompt_builder=_format_submission_for_policy,
            task_tag="guardrail_input_policy",
        )
        self.stage1_input_guardrail: ParallelGuardrail[
            SellerListingSubmission,
            GeneratedListingCopy,
        ] = ParallelGuardrail(
            name="stage_1_input_parallel_guardrail",
            evaluator=self.input_policy_judge,
            boundary=GuardrailBoundary.USER_FACING,
            generic_block_message=USER_FACING_BLOCK_MESSAGE,
        )

        self.claims_policy_judge: PolicyJudgeElement[GeneratedListingCopy] = PolicyJudgeElement(
            name="claims_policy_judge",
            llm_client=llm_client,
            policy_rubric=CLAIMS_POLICY_RUBRIC,
            prompt_builder=_format_copy_for_claims_policy,
            task_tag="guardrail_claims_policy",
        )
        self.stage2_claims_guardrail: SequentialGuardrail[GeneratedListingCopy] = (
            SequentialGuardrail(
                name="stage_2_claims_sequential_guardrail",
                evaluator=self.claims_policy_judge,
                boundary=GuardrailBoundary.INTERNAL,
            )
        )

        self.tool_validator = CatalogToolValidator()
        self.stage3_tool_guardrail: ExternalToolGuardrail[
            CatalogPublishRequest,
            CatalogPublishReceipt,
        ] = ExternalToolGuardrail(
            name="stage_3_catalog_tool_guardrail",
            evaluator=self.tool_validator,
            tool=self.publish_tool,
            boundary=GuardrailBoundary.EXTERNAL_TOOL,
        )

    async def run(self, input_data: SellerListingSubmission) -> CompliancePipelineResult:
        """Execute Stage 1 (Parallel), Stage 2 (Sequential), and Stage 3 (External Tool) gates."""
        stage1_outcome = await self.stage1_input_guardrail.run(
            ParallelGuardrailInput[SellerListingSubmission, GeneratedListingCopy](
                control_input=input_data,
                producer=lambda: self.copy_generator.run(input_data),
            )
        )
        if not stage1_outcome.passed or stage1_outcome.payload is None:
            return CompliancePipelineResult(
                sku=input_data.sku,
                published=False,
                blocked_at_stage=self.stage1_input_guardrail.name,
                blocked_boundary=stage1_outcome.boundary,
                feedback=stage1_outcome.feedback,
                violated_policies=stage1_outcome.violated_policies,
                producer_cancelled=stage1_outcome.producer_cancelled,
            )

        generated_copy = stage1_outcome.payload

        stage2_outcome = await self.stage2_claims_guardrail.run(generated_copy)
        if not stage2_outcome.passed or stage2_outcome.payload is None:
            return CompliancePipelineResult(
                sku=input_data.sku,
                published=False,
                blocked_at_stage=self.stage2_claims_guardrail.name,
                blocked_boundary=stage2_outcome.boundary,
                feedback=stage2_outcome.feedback,
                violated_policies=stage2_outcome.violated_policies,
                generated_copy=generated_copy,
            )

        publish_request = CatalogPublishRequest(
            sku=input_data.sku,
            seller_id=input_data.seller_id,
            category=input_data.category,
            headline=stage2_outcome.payload.headline,
            marketing_description=stage2_outcome.payload.marketing_description,
            bullet_points=stage2_outcome.payload.bullet_points,
            price_usd=input_data.price_usd,
            category_min_price_usd=input_data.category_min_price_usd,
        )

        stage3_outcome = await self.stage3_tool_guardrail.run(publish_request)
        if not stage3_outcome.passed or stage3_outcome.payload is None:
            return CompliancePipelineResult(
                sku=input_data.sku,
                published=False,
                blocked_at_stage=self.stage3_tool_guardrail.name,
                blocked_boundary=stage3_outcome.boundary,
                feedback=stage3_outcome.feedback,
                violated_policies=stage3_outcome.violated_policies,
                generated_copy=generated_copy,
            )

        return CompliancePipelineResult(
            sku=input_data.sku,
            published=True,
            feedback="Listing passed all compliance gates and was published to the catalog.",
            generated_copy=generated_copy,
            receipt=stage3_outcome.payload,
        )
