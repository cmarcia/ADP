"""End-to-end PR Triage & Customer Release Notes Pipeline composing all Errand variants."""

from collections.abc import Sequence
from typing import Any

from adp_patterns.core import Element, LLMClient
from adp_patterns.patterns.errand.compaction_errand import CompactionErrand
from adp_patterns.patterns.errand.editing_errand import EditingErrand
from adp_patterns.patterns.errand.editing_pipeline import EditingPipeline
from adp_patterns.patterns.errand.errand import Errand
from adp_patterns.patterns.errand.models import (
    CompactionDigest,
    PersonaReview,
    PRTriageReport,
    PullRequestInput,
    PullRequestMetadata,
    ReflectionInput,
    RiskLevel,
)
from adp_patterns.patterns.errand.persona_errand import PersonaErrand
from adp_patterns.patterns.errand.reflection_errand import ReflectionErrand
from adp_patterns.patterns.errand.structured_extraction_errand import (
    StructuredExtractionErrand,
)

_RISK_ORDER: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}

_DEFAULT_REFLECTION_CRITERIA: tuple[str, ...] = (
    "Every capability described in the release note is directly supported by the PR "
    "metadata or digest.",
    "If breaking_change is true, the release note clearly states the breaking change "
    "or upgrade impact.",
    "No internal codenames, internal database table names, or unverified SLA guarantees appear.",
)


class PRTriagePipeline(Element[PullRequestInput, PRTriageReport]):
    """Three-stage Errand pipeline for automated PR triage and verified release notes.

    Stage 1: Core Errand running StructuredExtractionErrand, PersonaErrand, and
             CompactionErrand in parallel, followed by deterministic reconciliation.
    Stage 2: EditingPipeline chaining jargon-to-customer and brand-compliance editors.
    Stage 3: ReflectionErrand verifying the polished release note against verified facts.
    """

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "pr_triage_pipeline",
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client

        metadata_errand: StructuredExtractionErrand[PullRequestMetadata] = (
            StructuredExtractionErrand(
                name="extract_pr_metadata",
                llm_client=llm_client,
                response_schema=PullRequestMetadata,
                extraction_instruction=(
                    "Extract structured pull request metadata from the title, description, "
                    "and unified git diff. Be precise about breaking_change and migration_required."
                ),
                input_formatter=self._format_pr_for_extraction,
                task_tag="pr_metadata_extraction",
            )
        )

        security_errand = PersonaErrand(
            name="security_readiness_review",
            llm_client=llm_client,
            persona_name="Principal Application Security & Production Readiness Engineer",
            persona_description=(
                "Audits pull request diffs for authentication flaws, replay vulnerabilities, "
                "unsafe logging, migration lock risks, and retry storms before release."
            ),
            evaluation_criteria=(
                "Check for secret or PII exposure in logs and error responses.",
                "Verify webhook signature validation, idempotency, and retry bounds.",
                "Assess database migration safety for zero-downtime deployment.",
            ),
            input_formatter=self._format_pr_for_security,
            task_tag="pr_security_persona",
        )

        compaction_errand = CompactionErrand(
            name="compact_review_thread",
            llm_client=llm_client,
            input_formatter=self._extract_review_comments,
            task_tag="pr_thread_compaction",
        )

        self._stage1_triage: Errand[PullRequestInput, dict[str, Any]] = Errand(
            name="stage1_parallel_triage",
            subtasks=(metadata_errand, security_errand, compaction_errand),
            reconcile=self._reconcile_stage1,
        )

        self._stage2_editing = EditingPipeline(
            name="stage2_release_note_editing",
            editors=(
                EditingErrand(
                    name="jargon_to_customer_editor",
                    llm_client=llm_client,
                    editing_instruction=(
                        "Rewrite this technical pull request seed into a clear, customer-facing "
                        "release note draft. Translate internal engineering jargon into user value "
                        "while preserving any breaking-change or migration notices."
                    ),
                    task_tag="edit_jargon_to_customer",
                ),
                EditingErrand(
                    name="brand_compliance_editor",
                    llm_client=llm_client,
                    editing_instruction=(
                        "Polish this customer release note for publication: use active voice, "
                        "concise bullet formatting, remove internal table/codename references, "
                        "and avoid unverified SLA or latency promises."
                    ),
                    task_tag="edit_brand_compliance",
                ),
            ),
        )

        self._stage3_reflection = ReflectionErrand(
            name="stage3_release_note_reflection",
            llm_client=llm_client,
            task_tag="reflection_release_note",
        )

    @staticmethod
    def _format_pr_for_extraction(pr: PullRequestInput) -> str:
        return (
            f"PR #{pr.pr_number}: {pr.title}\n"
            f"Author: {pr.author}\n"
            f"Description:\n{pr.description}\n\n"
            f"Diff:\n{pr.diff}"
        )

    @staticmethod
    def _format_pr_for_security(pr: PullRequestInput) -> str:
        return f"PR #{pr.pr_number}: {pr.title}\n\nDiff:\n{pr.diff}"

    @staticmethod
    def _extract_review_comments(pr: PullRequestInput) -> Sequence[str]:
        return pr.review_comments

    @staticmethod
    def _reconcile_stage1(
        pr: PullRequestInput,
        results: Sequence[Any],
    ) -> dict[str, Any]:
        metadata: PullRequestMetadata = results[0]
        security_review: PersonaReview = results[1]
        thread_digest: CompactionDigest = results[2]

        overall_risk = security_review.risk_level
        if metadata.breaking_change and _RISK_ORDER[overall_risk] < _RISK_ORDER[RiskLevel.HIGH]:
            overall_risk = RiskLevel.HIGH

        merge_blocked = bool(security_review.blocking_issues) or (
            overall_risk == RiskLevel.CRITICAL
        )

        decisions_text = "; ".join(thread_digest.decisions) or "None recorded"
        draft_seed = (
            f"PR #{pr.pr_number} ({metadata.change_type}): {pr.title}\n"
            f"Components: {', '.join(metadata.affected_components)}\n"
            f"Breaking change: {metadata.breaking_change}\n"
            f"Migration required: {metadata.migration_required}\n"
            f"Technical summary: {metadata.technical_summary}\n"
            f"Key review decisions: {decisions_text}"
        )

        return {
            "metadata": metadata,
            "security_review": security_review,
            "thread_digest": thread_digest,
            "overall_risk": overall_risk,
            "merge_blocked": merge_blocked,
            "draft_release_note": draft_seed,
        }

    async def run(self, input_data: PullRequestInput) -> PRTriageReport:
        """Execute Stage 1 (parallel triage), Stage 2 (editing), and Stage 3 (reflection)."""
        stage1 = await self._stage1_triage.run(input_data)

        metadata: PullRequestMetadata = stage1["metadata"]
        security_review: PersonaReview = stage1["security_review"]
        thread_digest: CompactionDigest = stage1["thread_digest"]
        draft_release_note: str = stage1["draft_release_note"]

        polished_release_note = await self._stage2_editing.run(draft_release_note)

        verified_source = (
            f"Change Type: {metadata.change_type}\n"
            f"Affected Components: {', '.join(metadata.affected_components)}\n"
            f"Breaking Change: {metadata.breaking_change}\n"
            f"Migration Required: {metadata.migration_required}\n"
            f"Technical Summary: {metadata.technical_summary}\n"
            f"Thread Digest Summary: {thread_digest.summary}\n"
            f"Thread Decisions: {'; '.join(thread_digest.decisions)}"
        )

        reflection_verdict = await self._stage3_reflection.run(
            ReflectionInput(
                candidate_output=polished_release_note,
                source_context=verified_source,
                criteria=_DEFAULT_REFLECTION_CRITERIA,
            )
        )

        return PRTriageReport(
            pr_number=input_data.pr_number,
            pr_title=input_data.title,
            overall_risk=stage1["overall_risk"],
            merge_blocked=stage1["merge_blocked"],
            metadata=metadata,
            security_review=security_review,
            thread_digest=thread_digest,
            draft_release_note=draft_release_note,
            polished_release_note=polished_release_note,
            reflection_verdict=reflection_verdict,
        )
