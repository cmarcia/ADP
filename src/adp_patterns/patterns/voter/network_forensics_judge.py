"""Specialist network-forensics committee judge scoring 0-100 alert risk."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import RiskScoreVote, SecurityAlert

NETWORK_FORENSICS_SYSTEM_INSTRUCTION = (
    "You are a Network Forensics Judge on a SOC risk scoring committee. "
    "Score the security alert's risk from 0 to 100 based primarily on network telemetry "
    "(egress anomalies, DNS beaconing, C2 channels, lateral movement, volume spikes). "
    "Return strictly valid JSON matching the RiskScoreVote schema."
)


def _build_network_judge_prompt(alert: SecurityAlert) -> str:
    """Render network-focused telemetry for the NetworkForensicsJudge."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Network Telemetry: {alert.network_telemetry}\n"
        f"Supporting Context (Identity): {alert.identity_telemetry}\n"
        f"Supporting Context (Runtime): {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Provide your 0-100 network forensics RiskScoreVote."
    )


class NetworkForensicsJudge(IntelligentElement[SecurityAlert, RiskScoreVote]):
    """Committee judge evaluating network-plane indicators on a 0-100 risk scale."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "network_forensics_judge",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=NETWORK_FORENSICS_SYSTEM_INSTRUCTION,
            prompt_builder=_build_network_judge_prompt,
            response_schema=RiskScoreVote,
            task_tag="committee_network_judge",
            temperature=temperature,
        )
