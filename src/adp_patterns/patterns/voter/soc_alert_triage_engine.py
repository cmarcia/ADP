"""End-to-end SOC Alert Triage Engine orchestrating all three Voter variants concurrently."""

import asyncio
from collections.abc import Callable, Sequence

from adp_patterns.core import Element, LLMClient
from adp_patterns.patterns.voter.attack_vector_hunter import AttackVectorHunter
from adp_patterns.patterns.voter.blast_radius_assessor import BlastRadiusAssessor
from adp_patterns.patterns.voter.cloud_runtime_judge import CloudRuntimeJudge
from adp_patterns.patterns.voter.committee_voter import CommitteeVoter
from adp_patterns.patterns.voter.compliance_notifier import ComplianceNotifier
from adp_patterns.patterns.voter.divergent_committee_voter import DivergentCommitteeVoter
from adp_patterns.patterns.voter.identity_access_judge import IdentityAccessJudge
from adp_patterns.patterns.voter.models import (
    AlertVote,
    CommitteeScoreResult,
    ContainmentAction,
    DivergentFindingsReport,
    MajorityVoteResult,
    RiskScoreVote,
    SecurityAlert,
    SOCTriageReport,
    SpecialistFinding,
)
from adp_patterns.patterns.voter.network_forensics_judge import NetworkForensicsJudge
from adp_patterns.patterns.voter.reconciliation import (
    aggregate_divergent_findings,
    reconcile_committee_scores,
    reconcile_majority_votes,
)
from adp_patterns.patterns.voter.triage_analyst_element import TriageAnalystElement
from adp_patterns.patterns.voter.voter import Voter


class SOCAlertTriageEngine(Element[SecurityAlert, SOCTriageReport]):
    """Orchestrate Majority Voter, CommitteeVoter, and DivergentCommitteeVoter in parallel."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "soc_alert_triage_engine",
        n_votes: int = 5,
        escalate_entropy_threshold: float = 0.65,
        high_disagreement_spread: int = 20,
        perturbation: Callable[[SecurityAlert, int], SecurityAlert] | None = None,
    ) -> None:
        super().__init__(name=name)
        self.escalate_entropy_threshold = escalate_entropy_threshold
        self.high_disagreement_spread = high_disagreement_spread

        self.triage_analyst = TriageAnalystElement(llm_client=llm_client)
        self.majority_voter: Voter[SecurityAlert, AlertVote, MajorityVoteResult[AlertVote]] = Voter(
            name="soc_majority_voter",
            worker=self.triage_analyst,
            reconcile=self._reconcile_triage_votes,
            n_votes=n_votes,
            perturbation=perturbation,
        )

        self.risk_committee: CommitteeVoter[
            SecurityAlert, RiskScoreVote, CommitteeScoreResult
        ] = CommitteeVoter(
            name="soc_risk_committee",
            members=(
                NetworkForensicsJudge(llm_client=llm_client),
                IdentityAccessJudge(llm_client=llm_client),
                CloudRuntimeJudge(llm_client=llm_client),
            ),
            reconcile=self._reconcile_risk_scores,
        )

        self.divergent_committee: DivergentCommitteeVoter[
            SecurityAlert, SpecialistFinding, DivergentFindingsReport
        ] = DivergentCommitteeVoter(
            name="soc_divergent_committee",
            specialists=(
                AttackVectorHunter(llm_client=llm_client),
                BlastRadiusAssessor(llm_client=llm_client),
                ComplianceNotifier(llm_client=llm_client),
            ),
            aggregate=aggregate_divergent_findings,
        )

    def _reconcile_triage_votes(
        self, votes: Sequence[AlertVote]
    ) -> MajorityVoteResult[AlertVote]:
        return reconcile_majority_votes(
            votes,
            label_extractor=lambda vote: vote.severity.value,
            escalate_entropy_threshold=self.escalate_entropy_threshold,
        )

    def _reconcile_risk_scores(self, votes: Sequence[RiskScoreVote]) -> CommitteeScoreResult:
        return reconcile_committee_scores(
            votes,
            high_disagreement_spread=self.high_disagreement_spread,
        )

    async def run(self, input_data: SecurityAlert) -> SOCTriageReport:
        """Run all three Voter stages concurrently and evaluate deterministic escalation gates."""
        majority_triage, committee_risk, divergent_analysis = await asyncio.gather(
            self.majority_voter.run(input_data),
            self.risk_committee.run(input_data),
            self.divergent_committee.run(input_data),
        )

        escalation_reasons: list[str] = []
        if majority_triage.requires_escalation:
            escalation_reasons.append(
                f"Majority vote normalized entropy {majority_triage.normalized_entropy:.4f} "
                f"reached escalation threshold {self.escalate_entropy_threshold:.2f}."
            )
        if committee_risk.high_disagreement:
            escalation_reasons.append(
                f"Committee risk score spread {committee_risk.score_spread} "
                f"reached disagreement threshold {self.high_disagreement_spread}."
            )

        escalated_to_human_lead = bool(escalation_reasons)
        final_severity = majority_triage.winning_vote.severity
        final_action = (
            ContainmentAction.ESCALATE_HUMAN
            if escalated_to_human_lead
            else majority_triage.winning_vote.recommended_action
        )

        return SOCTriageReport(
            alert_id=input_data.alert_id,
            alert_title=input_data.title,
            majority_triage=majority_triage,
            committee_risk=committee_risk,
            divergent_analysis=divergent_analysis,
            final_severity=final_severity,
            final_action=final_action,
            escalated_to_human_lead=escalated_to_human_lead,
            escalation_reasons=tuple(escalation_reasons),
        )
