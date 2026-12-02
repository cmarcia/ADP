"""Specialist identity-and-access committee judge scoring 0-100 alert risk."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import RiskScoreVote, SecurityAlert

IDENTITY_ACCESS_SYSTEM_INSTRUCTION = (
    "You are an Identity & Access Management (IAM) Judge on a SOC risk scoring committee. "
    "Score the security alert's risk from 0 to 100 based primarily on identity telemetry "
    "(credential exfiltration, token replay, privilege escalation, off-hours service accounts). "
    "Return strictly valid JSON matching the RiskScoreVote schema."
)


def _build_identity_judge_prompt(alert: SecurityAlert) -> str:
    """Render identity-focused telemetry for the IdentityAccessJudge."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Identity Telemetry: {alert.identity_telemetry}\n"
        f"Supporting Context (Network): {alert.network_telemetry}\n"
        f"Supporting Context (Runtime): {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Provide your 0-100 identity and access RiskScoreVote."
    )


class IdentityAccessJudge(IntelligentElement[SecurityAlert, RiskScoreVote]):
    """Committee judge evaluating IAM and identity telemetry on a 0-100 risk scale."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "identity_access_judge",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=IDENTITY_ACCESS_SYSTEM_INSTRUCTION,
            prompt_builder=_build_identity_judge_prompt,
            response_schema=RiskScoreVote,
            task_tag="committee_identity_judge",
            temperature=temperature,
        )
