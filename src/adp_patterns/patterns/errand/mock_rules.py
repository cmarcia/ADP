"""Pure factory providing deterministic MockRules for the PR Triage scenario."""

import json

from adp_patterns.core import MockRule


def build_pr_triage_mock_rules() -> tuple[MockRule, ...]:
    """Return realistic deterministic MockRules covering every stage of PRTriagePipeline."""
    metadata_payload = json.dumps(
        {
            "change_type": "security",
            "affected_components": [
                "payment-webhook-dispatcher",
                "hmac-auth-middleware",
                "webhook-delivery-migrations",
            ],
            "breaking_change": True,
            "migration_required": True,
            "technical_summary": (
                "Adds exponential backoff retries with jitter for payment webhook deliveries, "
                "enforces a 5-minute HMAC-SHA256 timestamp replay window via X-Webhook-Timestamp, "
                "and introduces a unique idempotency_key index on webhook_deliveries."
            ),
        }
    )

    security_json = json.dumps(
        {
            "persona": "Principal Application Security & Production Readiness Engineer",
            "risk_level": "high",
            "findings": [
                (
                    "Debug log statement prints the raw X-Webhook-Signature header on retry "
                    "failures, risking signature oracle leakage."
                ),
                (
                    "CREATE UNIQUE INDEX on webhook_deliveries omits CONCURRENTLY, which will "
                    "lock writes during production deployment."
                ),
                "Exponential backoff retry loop is properly capped at 5 attempts with jitter.",
            ],
            "blocking_issues": [
                "Remove raw X-Webhook-Signature header value from warning/debug logs.",
                (
                    "Use CREATE UNIQUE INDEX CONCURRENTLY for the webhook_deliveries "
                    "idempotency_key migration."
                ),
            ],
            "recommendation": (
                "Block merge until signature logging is redacted and the migration index "
                "is switched to CONCURRENTLY for zero-downtime rollout."
            ),
        }
    )
    persona_payload = (
        "Internal scratchpad (discarded at PersonaErrand boundary):\n"
        "1. Checking webhook_dispatcher.py lines 42-68: retry cap is 5, jitter present.\n"
        "2. Line 57 logs raw signature header -> security finding (blocking).\n"
        "3. Migration 0042 creates unique index without CONCURRENTLY -> write lock risk.\n"
        f"<result>\n{security_json}\n</result>"
    )

    compaction_payload = json.dumps(
        {
            "decisions": [
                (
                    "Keep legacy unsigned webhook tolerance enabled for 30 days behind a "
                    "deprecation warning header."
                ),
                "Require X-Webhook-Timestamp on all v2 webhook endpoints starting in this release.",
            ],
            "open_questions": [
                (
                    "Confirm whether enterprise sandbox tenants need an automated migration "
                    "notice email."
                ),
            ],
            "action_items": [
                "Switch migration 0042 to CREATE UNIQUE INDEX CONCURRENTLY before merge.",
                "Redact X-Webhook-Signature from retry failure logs.",
            ],
            "summary": (
                "Reviewers agreed to require X-Webhook-Timestamp for replay protection while "
                "maintaining a 30-day deprecation window for legacy integrations, pending two "
                "pre-merge fixes for log redaction and non-blocking index creation."
            ),
        }
    )

    jargon_to_customer_payload = (
        "Payment Webhook Reliability and Replay Protection Update:\n"
        "- Automatic Retries: Payment webhooks now retry failed deliveries automatically "
        "with exponential backoff and jitter to improve delivery resilience.\n"
        "- Stronger Security (Breaking Change for v2 Endpoints): Webhook requests now enforce "
        "a 5-minute timestamp replay window using the X-Webhook-Timestamp header.\n"
        "- Upgrade Impact: Legacy integrations receive a 30-day deprecation period with "
        "warning headers before strict enforcement. A database migration is included for "
        "self-hosted deployments."
    )

    brand_compliance_payload = (
        "Payment Webhooks: Automatic Retries and Replay Protection\n"
        "- Improve delivery reliability with automatic exponential-backoff retries for "
        "transient webhook failures.\n"
        "- Protect integrations against replay attacks with a 5-minute timestamp validation "
        "window (X-Webhook-Timestamp).\n"
        "- Action Required (Breaking Change): v2 webhook consumers must include and validate the "
        "X-Webhook-Timestamp header. Legacy integrations remain supported for a 30-day deprecation "
        "period; self-hosted operators should run the included database migration before upgrading."
    )

    reflection_payload = json.dumps(
        {
            "passed": True,
            "reasoning": (
                "The polished release note accurately reflects the verified retry behavior, "
                "5-minute replay window, breaking-change notice, 30-day deprecation period, "
                "and migration requirement without leaking internal tables or fabricating SLAs."
            ),
            "issues": [],
        }
    )

    return (
        MockRule(task_tag="pr_metadata_extraction", response_text=metadata_payload),
        MockRule(task_tag="pr_security_persona", response_text=persona_payload),
        MockRule(task_tag="pr_thread_compaction", response_text=compaction_payload),
        MockRule(task_tag="edit_jargon_to_customer", response_text=jargon_to_customer_payload),
        MockRule(task_tag="edit_brand_compliance", response_text=brand_compliance_payload),
        MockRule(task_tag="reflection_release_note", response_text=reflection_payload),
    )
