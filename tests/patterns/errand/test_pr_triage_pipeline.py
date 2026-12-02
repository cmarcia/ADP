"""End-to-end integration tests for PRTriagePipeline."""

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.errand import (
    PRTriagePipeline,
    PRTriageReport,
    PullRequestInput,
    RiskLevel,
)


async def test_pr_triage_pipeline_end_to_end(
    pr_triage_mock_client: MockLLMClient,
    sample_pr_input: PullRequestInput,
) -> None:
    pipeline = PRTriagePipeline(llm_client=pr_triage_mock_client)

    report = await pipeline.run(sample_pr_input)

    assert isinstance(report, PRTriageReport)
    assert report.pr_number == 482
    assert report.overall_risk == RiskLevel.HIGH
    assert report.merge_blocked is True
    assert report.metadata.breaking_change is True
    assert report.metadata.migration_required is True
    assert len(report.security_review.blocking_issues) == 2
    assert len(report.thread_digest.decisions) == 2
    assert "Replay Protection" in report.polished_release_note
    assert report.reflection_verdict.passed is True

    # Verify all 6 LLM calls occurred across Stage 1 (3), Stage 2 (2), Stage 3 (1).
    called_tags = [call.task_tag for call in pr_triage_mock_client.calls]
    assert set(called_tags[:3]) == {
        "pr_metadata_extraction",
        "pr_security_persona",
        "pr_thread_compaction",
    }
    assert called_tags[3:] == [
        "edit_jargon_to_customer",
        "edit_brand_compliance",
        "reflection_release_note",
    ]
