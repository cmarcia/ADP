"""Divergent specialist focused on MITRE ATT&CK vectors, C2, and persistence."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import SecurityAlert, SpecialistFinding

ATTACK_VECTOR_SYSTEM_INSTRUCTION = (
    "You are an Attack Vector Threat Hunter in a SOC divergent specialist committee. "
    "Analyze the alert strictly for MITRE ATT&CK techniques, initial access vectors, "
    "command-and-control channels, and persistence mechanisms. "
    "Return strictly valid JSON matching the SpecialistFinding schema."
)


def _build_attack_vector_prompt(alert: SecurityAlert) -> str:
    """Render alert telemetry for MITRE ATT&CK and persistence hunting."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Network Telemetry: {alert.network_telemetry}\n"
        f"Identity Telemetry: {alert.identity_telemetry}\n"
        f"Cloud Runtime Telemetry: {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Identify MITRE ATT&CK techniques, persistence risks, and threat-hunting actions."
    )


class AttackVectorHunter(IntelligentElement[SecurityAlert, SpecialistFinding]):
    """Divergent specialist extracting MITRE ATT&CK and persistence findings."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "attack_vector_hunter",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=ATTACK_VECTOR_SYSTEM_INSTRUCTION,
            prompt_builder=_build_attack_vector_prompt,
            response_schema=SpecialistFinding,
            task_tag="divergent_attack_vector",
            temperature=temperature,
        )
