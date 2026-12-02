"""Specialist cloud-runtime committee judge scoring 0-100 alert risk."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import RiskScoreVote, SecurityAlert

CLOUD_RUNTIME_SYSTEM_INSTRUCTION = (
    "You are a Cloud Runtime & Workload Security Judge on a SOC risk scoring committee. "
    "Score the security alert's risk from 0 to 100 based primarily on cloud runtime telemetry "
    "(rootkits, unsigned kernel modules, container escapes, unexpected processes, file tampering). "
    "Return strictly valid JSON matching the RiskScoreVote schema."
)


def _build_runtime_judge_prompt(alert: SecurityAlert) -> str:
    """Render runtime-focused telemetry for the CloudRuntimeJudge."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Cloud Runtime Telemetry: {alert.cloud_runtime_telemetry}\n"
        f"Supporting Context (Network): {alert.network_telemetry}\n"
        f"Supporting Context (Identity): {alert.identity_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Provide your 0-100 cloud runtime RiskScoreVote."
    )


class CloudRuntimeJudge(IntelligentElement[SecurityAlert, RiskScoreVote]):
    """Committee judge evaluating cloud workload and host telemetry on a 0-100 risk scale."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "cloud_runtime_judge",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=CLOUD_RUNTIME_SYSTEM_INSTRUCTION,
            prompt_builder=_build_runtime_judge_prompt,
            response_schema=RiskScoreVote,
            task_tag="committee_cloud_runtime_judge",
            temperature=temperature,
        )
