"""Unit tests for all five Chapter 3 Errand variants."""

import json

import pytest

from adp_patterns.core import MockLLMClient, MockRule, StructuredOutputError
from adp_patterns.patterns.errand import (
    CompactionDigest,
    CompactionErrand,
    EditingErrand,
    EditingPipeline,
    PersonaErrand,
    PullRequestMetadata,
    ReflectionErrand,
    ReflectionInput,
    RiskLevel,
    StructuredExtractionErrand,
)


async def test_structured_extraction_errand_returns_typed_metadata() -> None:
    payload = json.dumps(
        {
            "change_type": "feature",
            "affected_components": ["billing-api"],
            "breaking_change": False,
            "migration_required": False,
            "technical_summary": "Adds pagination to invoice listing endpoint.",
        }
    )
    client = MockLLMClient(rules=(MockRule(task_tag="extract", response_text=payload),))
    errand: StructuredExtractionErrand[PullRequestMetadata] = StructuredExtractionErrand(
        name="extract_meta",
        llm_client=client,
        response_schema=PullRequestMetadata,
        extraction_instruction="Extract metadata.",
        task_tag="extract",
    )

    result = await errand.run("diff --git a/invoices.py b/invoices.py")

    assert isinstance(result, PullRequestMetadata)
    assert result.change_type == "feature"
    assert result.affected_components == ("billing-api",)


async def test_persona_errand_extracts_result_tag_and_discards_reasoning() -> None:
    review_json = json.dumps(
        {
            "persona": "Security Engineer",
            "risk_level": "medium",
            "findings": ["Missing rate limit on login route."],
            "blocking_issues": [],
            "recommendation": "Add rate limiting in follow-up PR.",
        }
    )
    raw_output = (
        "SECRET_REASONING_TRACE: inspecting line 12 and line 48...\n"
        f"<result>\n{review_json}\n</result>\n"
        "Trailing notes that should also be discarded."
    )
    client = MockLLMClient(rules=(MockRule(task_tag="persona", response_text=raw_output),))
    errand = PersonaErrand(
        name="sec_persona",
        llm_client=client,
        persona_name="Security Engineer",
        persona_description="Reviews code for security flaws.",
        evaluation_criteria=("Check authentication and rate limiting.",),
        task_tag="persona",
    )

    review = await errand.run("diff content")

    assert review.persona == "Security Engineer"
    assert review.risk_level == RiskLevel.MEDIUM
    assert "SECRET_REASONING_TRACE" not in review.model_dump_json()


async def test_persona_errand_raises_when_result_tags_missing() -> None:
    client = MockLLMClient(
        rules=(MockRule(task_tag="persona", response_text="No result tags here."),)
    )
    errand = PersonaErrand(
        name="sec_persona",
        llm_client=client,
        persona_name="Security Engineer",
        persona_description="Reviews code.",
        evaluation_criteria=("Check auth.",),
        task_tag="persona",
    )

    with pytest.raises(StructuredOutputError):
        await errand.run("diff content")


async def test_compaction_errand_handles_messages_and_empty_threads() -> None:
    digest_json = json.dumps(
        {
            "decisions": ["Keep backward compatibility for 30 days."],
            "open_questions": [],
            "action_items": ["Update docs."],
            "summary": "Agreed on 30-day compatibility window.",
        }
    )
    client = MockLLMClient(rules=(MockRule(task_tag="compact", response_text=digest_json),))
    errand = CompactionErrand(name="compact_thread", llm_client=client, task_tag="compact")

    digest = await errand.run(["nit: whitespace", "decision: keep compat for 30 days"])
    empty_digest = await errand.run([])

    assert isinstance(digest, CompactionDigest)
    assert digest.decisions == ("Keep backward compatibility for 30 days.",)
    assert empty_digest.decisions == ()
    assert len(client.calls) == 1


async def test_editing_pipeline_chains_editors_in_order() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(task_tag="pass_1", prompt_contains="raw", response_text="  step1 output  "),
            MockRule(
                task_tag="pass_2",
                prompt_contains="step1 output",
                response_text="final polished output",
            ),
        )
    )
    pipeline = EditingPipeline(
        name="two_pass_editor",
        editors=(
            EditingErrand("e1", client, "Simplify jargon.", task_tag="pass_1"),
            EditingErrand("e2", client, "Apply brand voice.", task_tag="pass_2"),
        ),
    )

    result = await pipeline.run("raw engineering seed")

    assert result == "final polished output"
    assert [call.task_tag for call in client.calls] == ["pass_1", "pass_2"]


def test_editing_pipeline_rejects_empty_editors() -> None:
    with pytest.raises(ValueError):
        EditingPipeline(name="empty", editors=())


async def test_reflection_errand_returns_passing_and_failing_verdicts() -> None:
    pass_json = json.dumps(
        {"passed": True, "reasoning": "All claims verified.", "issues": []}
    )
    fail_json = json.dumps(
        {
            "passed": False,
            "reasoning": "Claimed 99.99% SLA not supported by diff.",
            "issues": ["Unsubstantiated SLA claim."],
        }
    )
    client = MockLLMClient(
        rules=(
            MockRule(
                task_tag="reflect",
                prompt_contains="99.99% SLA",
                response_text=fail_json,
            ),
            MockRule(task_tag="reflect", response_text=pass_json),
        )
    )
    errand = ReflectionErrand(name="reflect_gate", llm_client=client, task_tag="reflect")

    passing = await errand.run(
        ReflectionInput(
            candidate_output="Adds automatic webhook retries.",
            source_context="Diff adds exponential backoff webhook retries.",
            criteria=("No fabricated claims.",),
        )
    )
    failing = await errand.run(
        ReflectionInput(
            candidate_output="Guarantees 99.99% SLA on webhook delivery.",
            source_context="Diff adds exponential backoff webhook retries.",
            criteria=("No unverified SLA guarantees.",),
        )
    )

    assert passing.passed is True
    assert passing.issues == ()
    assert failing.passed is False
    assert failing.issues == ("Unsubstantiated SLA claim.",)
