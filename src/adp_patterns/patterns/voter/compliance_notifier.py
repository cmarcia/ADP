"""Divergent specialist checking regulatory breach notification and legal hold duties."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import SecurityAlert, SpecialistFinding

COMPLIANCE_NOTIFIER_SYSTEM_INSTRUCTION = (
    "You are a Regulatory Compliance & Legal Hold Specialist in a SOC divergent committee. "
    "Analyze the alert strictly for statutory breach notification obligations "
    "(such as GDPR 72-hour reporting, SOC2 incident logging, PCI-DSS scope) and forensic "
    "evidence preservation requirements that must never be outvoted by technical teams. "
    "Return strictly valid JSON matching the SpecialistFinding schema."
)


def _build_compliance_prompt(alert: SecurityAlert) -> str:
    """Render alert telemetry for regulatory compliance and evidence preservation review."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Timestamp (UTC): {alert.timestamp_utc}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Network Telemetry: {alert.network_telemetry}\n"
        f"Identity Telemetry: {alert.identity_telemetry}\n"
        f"Cloud Runtime Telemetry: {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Identify regulatory notification clocks, legal holds, and audit preservation actions."
    )


class ComplianceNotifier(IntelligentElement[SecurityAlert, SpecialistFinding]):
    """Divergent specialist surfacing non-reductive regulatory and compliance obligations."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "compliance_notifier",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=COMPLIANCE_NOTIFIER_SYSTEM_INSTRUCTION,
            prompt_builder=_build_compliance_prompt,
            response_schema=SpecialistFinding,
            task_tag="divergent_compliance",
            temperature=temperature,
        )
