"""Deterministic majority-voting reconciliation result with Shannon entropy metrics."""

from pydantic import BaseModel, ConfigDict, Field


class MajorityVoteResult[VoteT](BaseModel):
    """Immutable audit record of a majority vote, distribution, and entropy."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    winning_label: str
    winning_vote: VoteT
    votes: tuple[VoteT, ...]
    vote_counts: dict[str, int]
    vote_distribution: dict[str, float]
    total_votes: int = Field(ge=1)
    agreement_ratio: float = Field(ge=0.0, le=1.0)
    shannon_entropy_bits: float = Field(ge=0.0)
    normalized_entropy: float = Field(ge=0.0, le=1.0)
    is_unanimous: bool
    requires_escalation: bool
