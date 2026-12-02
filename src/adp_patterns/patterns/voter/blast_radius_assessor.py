"""Divergent specialist assessing production blast radius and containment collateral."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.voter.models import SecurityAlert, SpecialistFinding

BLAST_RADIUS_SYSTEM_INSTRUCTION = (
    "You are a Production Blast Radius Assessor in a SOC divergent specialist committee. "
    "Analyze the alert strictly for service dependencies, customer data exposure, "
    "downstream operational impact, and collateral risk of automated containment actions. "
    "Return strictly valid JSON matching the SpecialistFinding schema."
)


def _build_blast_radius_prompt(alert: SecurityAlert) -> str:
    """Render alert telemetry for production blast-radius analysis."""
    indicators = ", ".join(alert.raw_indicators) or "none"
    return (
        f"Alert ID: {alert.alert_id}\n"
        f"Title: {alert.title}\n"
        f"Source System: {alert.source_system}\n"
        f"Affected Asset: {alert.affected_asset}\n"
        f"Network Telemetry: {alert.network_telemetry}\n"
        f"Identity Telemetry: {alert.identity_telemetry}\n"
        f"Cloud Runtime Telemetry: {alert.cloud_runtime_telemetry}\n"
        f"Raw Indicators: {indicators}\n"
        "Assess production blast radius, data exposure, and safe containment precautions."
    )


class BlastRadiusAssessor(IntelligentElement[SecurityAlert, SpecialistFinding]):
    """Divergent specialist evaluating service impact and containment collateral."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "blast_radius_assessor",
        temperature: float = 0.2,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=BLAST_RADIUS_SYSTEM_INSTRUCTION,
            prompt_builder=_build_blast_radius_prompt,
            response_schema=SpecialistFinding,
            task_tag="divergent_blast_radius",
            temperature=temperature,
        )
