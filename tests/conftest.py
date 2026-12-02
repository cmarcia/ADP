"""Shared pytest fixtures for core and pattern test suites."""

import pytest

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.errand import PullRequestInput, build_pr_triage_mock_rules


@pytest.fixture
def pr_triage_mock_client() -> MockLLMClient:
    """Return a MockLLMClient preloaded with PR Triage mock rules."""
    return MockLLMClient(rules=build_pr_triage_mock_rules())


@pytest.fixture
def sample_pr_input() -> PullRequestInput:
    """Return a realistic PullRequestInput for pipeline tests."""
    return PullRequestInput(
        pr_number=482,
        title="Add payment webhook retries, HMAC replay protection, and idempotency index",
        author="alex-rivera",
        description="Adds retries, 5-minute replay protection, and an idempotency index.",
        diff="--- a/webhook.py\n+++ b/webhook.py\n+logger.warning('sig=%s', signature)\n",
        review_comments=(
            "@dev_alex: Sort imports please.",
            "@sec_priya: Redact raw signature from logs.",
            "@dba_kenji: Use CREATE UNIQUE INDEX CONCURRENTLY.",
            "@pm_elena: Keep 30-day legacy deprecation window.",
        ),
    )
