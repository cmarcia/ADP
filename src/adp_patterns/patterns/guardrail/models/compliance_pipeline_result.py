"""End-to-end compliance pipeline outcome emitted by ListingComplianceGatekeeper."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.guardrail.models.catalog_publish_receipt import CatalogPublishReceipt
from adp_patterns.patterns.guardrail.models.generated_listing_copy import GeneratedListingCopy
from adp_patterns.patterns.guardrail.models.guardrail_boundary import GuardrailBoundary


class CompliancePipelineResult(BaseModel):
    """Final audit record summarizing publication or stage-level guardrail blocking."""

    model_config = ConfigDict(frozen=True)

    sku: str
    published: bool
    blocked_at_stage: str | None = None
    blocked_boundary: GuardrailBoundary | None = None
    feedback: str = ""
    violated_policies: tuple[str, ...] = ()
    producer_cancelled: bool = False
    generated_copy: GeneratedListingCopy | None = None
    receipt: CatalogPublishReceipt | None = None
