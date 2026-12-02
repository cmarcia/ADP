"""End-to-end SOC alert triage audit report combining all three Voter stages."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.voter.models.alert_severity import AlertSeverity
from adp_patterns.patterns.voter.models.alert_vote import AlertVote
from adp_patterns.patterns.voter.models.committee_score_result import CommitteeScoreResult
from adp_patterns.patterns.voter.models.containment_action import ContainmentAction
from adp_patterns.patterns.voter.models.divergent_findings_report import DivergentFindingsReport
from adp_patterns.patterns.voter.models.majority_vote_result import MajorityVoteResult


class SOCTriageReport(BaseModel):
    """Immutable audit trail for multi-stage SOC alert consensus and routing."""

    model_config = ConfigDict(frozen=True)

    alert_id: str
    alert_title: str
    majority_triage: MajorityVoteResult[AlertVote]
    committee_risk: CommitteeScoreResult
    divergent_analysis: DivergentFindingsReport
    final_severity: AlertSeverity
    final_action: ContainmentAction
    escalated_to_human_lead: bool
    escalation_reasons: tuple[str, ...] = ()
