"""Runnable CLI example for Pattern 01: Errand (PR Triage & Release Notes Pipeline)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory
from adp_patterns.patterns.errand import (
    PRTriagePipeline,
    PRTriageReport,
    PullRequestInput,
    build_pr_triage_mock_rules,
)

SAMPLE_DIFF = """\
diff --git a/services/billing/webhook_dispatcher.py b/services/billing/webhook_dispatcher.py
index 8d2f41a..b91c03e 100644
--- a/services/billing/webhook_dispatcher.py
+++ b/services/billing/webhook_dispatcher.py
@@ -38,9 +38,24 @@ async def dispatch_payment_webhook(delivery, payload, secret):
-    response = await http_client.post(delivery.url, json=payload)
-    return response.status_code == 200
+    timestamp = str(int(time.time()))
+    signature = compute_hmac_sha256(secret, f"{timestamp}.{payload}")
+    headers = {
+        "X-Webhook-Timestamp": timestamp,
+        "X-Webhook-Signature": signature,
+    }
+    for attempt in range(1, 6):
+        response = await http_client.post(delivery.url, data=payload, headers=headers)
+        if response.status_code < 500:
+            return response.status_code < 300
+        logger.warning(
+            "Webhook retry attempt=%s url=%s sig=%s",
+            attempt,
+            delivery.url,
+            signature,
+        )
+        await asyncio.sleep((2 ** attempt) + random.uniform(0.1, 0.5))
+    return False
diff --git a/migrations/0042_webhook_idempotency.sql b/migrations/0042_webhook_idempotency.sql
new file mode 100644
--- /dev/null
+++ b/migrations/0042_webhook_idempotency.sql
@@ -0,0 +1,2 @@
+ALTER TABLE webhook_deliveries ADD COLUMN idempotency_key VARCHAR(128);
+CREATE UNIQUE INDEX idx_webhook_deliveries_idempotency ON webhook_deliveries (idempotency_key);
"""

SAMPLE_COMMENTS: tuple[str, ...] = (
    "@dev_alex: Quick nit, can we sort imports alphabetically in webhook_dispatcher.py?",
    (
        "@sec_priya: Good retry cap, but please check line 51 - we should not log the "
        "raw X-Webhook-Signature header on failures."
    ),
    (
        "@dev_maya: Haha, also reminds me of the 2023 webhook storm when staging spammed "
        "Slack for 4 hours."
    ),
    (
        "@dba_kenji: Heads up on migration 0042: CREATE UNIQUE INDEX without CONCURRENTLY "
        "will block writes on webhook_deliveries in prod."
    ),
    (
        "@pm_elena: For customer rollout, let's require X-Webhook-Timestamp on v2 endpoints "
        "now and keep legacy unsigned tolerance for 30 days with a deprecation header."
    ),
    (
        "@dev_alex: SGTM! Also should we send an automated migration notice email to "
        "enterprise sandbox tenants?"
    ),
)


def build_sample_pr() -> PullRequestInput:
    """Create a realistic payment webhook PR with a security finding and noisy review thread."""
    return PullRequestInput(
        pr_number=482,
        title="Add payment webhook retries, HMAC replay protection, and idempotency index",
        author="alex-rivera",
        description=(
            "Implements exponential backoff retries (up to 5 attempts with jitter) for payment "
            "webhooks, enforces a 5-minute HMAC-SHA256 replay window via X-Webhook-Timestamp, "
            "and adds a unique idempotency_key index to prevent duplicate delivery records."
        ),
        diff=SAMPLE_DIFF,
        review_comments=SAMPLE_COMMENTS,
    )


def format_report(report: PRTriageReport, *, mode_label: str, model_name: str) -> str:
    """Format PRTriageReport into a clean, structured ASCII CLI summary."""
    divider = "=" * 78
    sub_divider = "-" * 78
    lines: list[str] = [
        divider,
        "ADP PATTERN 01: ERRAND - AUTOMATED PR TRIAGE & CUSTOMER RELEASE NOTES",
        divider,
        f"Execution Mode : {mode_label}",
        f"Model          : {model_name}",
        f"Pull Request   : #{report.pr_number} - {report.pr_title}",
        f"Overall Risk   : {report.overall_risk.value.upper()}",
        f"Merge Blocked  : {'YES' if report.merge_blocked else 'NO'}",
        "",
        sub_divider,
        "STAGE 1A: STRUCTURED EXTRACTION ERRAND (PullRequestMetadata)",
        sub_divider,
        f"Change Type        : {report.metadata.change_type}",
        f"Affected Components: {', '.join(report.metadata.affected_components)}",
        f"Breaking Change    : {report.metadata.breaking_change}",
        f"Migration Required : {report.metadata.migration_required}",
        f"Technical Summary  : {report.metadata.technical_summary}",
        "",
        sub_divider,
        "STAGE 1B: PERSONA ERRAND (Security & Production Readiness Review)",
        sub_divider,
        f"Persona        : {report.security_review.persona}",
        f"Risk Level     : {report.security_review.risk_level.value.upper()}",
        "Findings:",
    ]
    for finding in report.security_review.findings:
        lines.append(f"  - {finding}")
    lines.append("Blocking Issues:")
    if report.security_review.blocking_issues:
        for issue in report.security_review.blocking_issues:
            lines.append(f"  [BLOCK] {issue}")
    else:
        lines.append("  - None")
    lines.append(f"Recommendation : {report.security_review.recommendation}")

    lines.extend(
        [
            "",
            sub_divider,
            "STAGE 1C: COMPACTION ERRAND (Review Thread Digest)",
            sub_divider,
            f"Summary: {report.thread_digest.summary}",
            "Decisions:",
        ]
    )
    for decision in report.thread_digest.decisions:
        lines.append(f"  - {decision}")
    lines.append("Action Items:")
    for item in report.thread_digest.action_items:
        lines.append(f"  - {item}")
    lines.append("Open Questions:")
    for question in report.thread_digest.open_questions:
        lines.append(f"  - {question}")

    lines.extend(
        [
            "",
            sub_divider,
            "STAGE 2: EDITING PIPELINE (Polished Customer Release Note)",
            sub_divider,
            report.polished_release_note,
            "",
            sub_divider,
            "STAGE 3: REFLECTION ERRAND (Binary Faithfulness Gate)",
            sub_divider,
            f"Verdict   : {'PASSED' if report.reflection_verdict.passed else 'FAILED'}",
            f"Reasoning : {report.reflection_verdict.reasoning}",
        ]
    )
    if report.reflection_verdict.issues:
        lines.append("Issues:")
        for issue in report.reflection_verdict.issues:
            lines.append(f"  - {issue}")
    else:
        lines.append("Issues    : None")
    lines.append(divider)
    return "\n".join(lines)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the PR Triage Errand demo."""
    parser = argparse.ArgumentParser(
        description="Run Pattern 01 (Errand): Automated PR Triage & Release Notes Pipeline."
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient mode even if GEMINI_API_KEY is set.",
    )
    return parser.parse_args(argv)


async def run_demo(force_mock: bool = False) -> PRTriageReport:
    """Load config, run PRTriagePipeline on the sample PR, and print the report."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_pr_triage_mock_rules(),
    )
    mode_label = "MOCK (Offline Deterministic)" if config.is_mock_mode else "LIVE (Google Gemini)"
    try:
        pipeline = PRTriagePipeline(llm_client=client)
        report = await pipeline.run(build_sample_pr())
    finally:
        await client.aclose()

    print(format_report(report, mode_label=mode_label, model_name=config.model_name))
    return report


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
