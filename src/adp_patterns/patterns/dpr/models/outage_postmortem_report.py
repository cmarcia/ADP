"""End-to-end report emitted by OutagePostmortemEngine combining all four DPR outputs."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.dpr.models.postmortem_synthesis import PostmortemSynthesis
from adp_patterns.patterns.dpr.models.remediation_plan import RemediationPlan
from adp_patterns.patterns.dpr.models.root_cause_vote import RootCauseVote
from adp_patterns.patterns.retriever.models import RetrievalResult
from adp_patterns.patterns.voter.models import MajorityVoteResult


class OutagePostmortemReport(BaseModel):
    """Aggregated SRE incident report from Core DPR, DecomposeVoter, DecomposeRetriever, and RPR."""

    model_config = ConfigDict(frozen=True)

    incident_id: str = Field(min_length=1)
    fragment_count: int = Field(ge=1)
    postmortem: PostmortemSynthesis
    root_cause_consensus: MajorityVoteResult[RootCauseVote]
    forensic_retrieval: RetrievalResult
    remediation_plan: RemediationPlan
