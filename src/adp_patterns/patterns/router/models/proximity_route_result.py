"""Audited result envelope returned by a decentralized ProximityRouter network."""

from pydantic import BaseModel, ConfigDict, Field


class ProximityRouteResult[OutputT](BaseModel):
    """Records the terminal peer, full hop trace, remaining TTL, and output."""

    model_config = ConfigDict(frozen=True)

    handled_by: str
    hop_trace: tuple[str, ...]
    remaining_ttl: int = Field(ge=0)
    output: OutputT
