"""Non-reductive aggregated report produced by a DivergentCommitteeVoter."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.voter.models.specialist_finding import SpecialistFinding


class DivergentFindingsReport(BaseModel):
    """Consolidated report preserving every specialist's unique findings and flags."""

    model_config = ConfigDict(frozen=True)

    findings: tuple[SpecialistFinding, ...]
    all_critical_flags: tuple[str, ...]
    consolidated_actions: tuple[str, ...]
    specialist_domains: tuple[str, ...]
