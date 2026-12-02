"""Statistical reconciliation result produced by a CommitteeVoter panel."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.voter.models.risk_score_vote import RiskScoreVote


class CommitteeScoreResult(BaseModel):
    """Immutable summary of committee risk scores and inter-judge disagreement."""

    model_config = ConfigDict(frozen=True)

    votes: tuple[RiskScoreVote, ...]
    mean_score: float = Field(ge=0.0, le=100.0)
    median_score: float = Field(ge=0.0, le=100.0)
    min_score: int = Field(ge=0, le=100)
    max_score: int = Field(ge=0, le=100)
    std_dev: float = Field(ge=0.0)
    score_spread: int = Field(ge=0, le=100)
    high_disagreement: bool
