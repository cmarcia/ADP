"""End-to-end triage report returned by PRTriagePipeline."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.errand.models.compaction_digest import CompactionDigest
from adp_patterns.patterns.errand.models.persona_review import PersonaReview
from adp_patterns.patterns.errand.models.pull_request_metadata import PullRequestMetadata
from adp_patterns.patterns.errand.models.reflection_verdict import ReflectionVerdict
from adp_patterns.patterns.errand.models.risk_level import RiskLevel


class PRTriageReport(BaseModel):
    """Complete output of the three-stage PR Triage and Release Notes pipeline."""

    model_config = ConfigDict(frozen=True)

    pr_number: int = Field(gt=0)
    pr_title: str = Field(min_length=1)
    overall_risk: RiskLevel
    merge_blocked: bool
    metadata: PullRequestMetadata
    security_review: PersonaReview
    thread_digest: CompactionDigest
    draft_release_note: str = Field(min_length=1)
    polished_release_note: str = Field(min_length=1)
    reflection_verdict: ReflectionVerdict
