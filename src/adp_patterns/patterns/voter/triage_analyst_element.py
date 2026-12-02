"""Stochastic SOC triage analyst IntelligentElement used as the repeated Voter worker."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import AlertVote, SecurityAlert

TRIAGE_ANALYST_SYSTEM_INSTRUCTION = (
    "You are a senior Tier-2 Security Operations Center (SOC) analyst triaging an active "
    "security alert. Evaluate network, identity, and cloud runtime telemetry independently. "
    "Return strictly valid JSON matching the AlertVote schema with severity "
    "(low, medium, high, critical), recommended_action "
    "(monitor, revoke_credentials, block_egress, isolate_host, escalate_human), "
    "concise rationale, and key_indicators."
)


def _build_triage_prompt(alert: SecurityAlert) -> str:
    """Render a SecurityAlert into a structured SOC triage prompt."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Timestamp (UTC): {alert.timestamp_utc}\n"
        f"Source System: {alert.source_system}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Network Telemetry: {alert.network_telemetry}\n"
        f"Identity Telemetry: {alert.identity_telemetry}\n"
        f"Cloud Runtime Telemetry: {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Classify the alert severity and recommend the immediate containment action."
    )


class TriageAnalystElement(IntelligentElement[SecurityAlert, AlertVote]):
    """Stochastic IntelligentElement producing an independent SOC AlertVote."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "triage_analyst",
        temperature: float = 0.7,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=TRIAGE_ANALYST_SYSTEM_INSTRUCTION,
            prompt_builder=_build_triage_prompt,
            response_schema=AlertVote,
            task_tag="soc_alert_triage",
            temperature=temperature,
        )
