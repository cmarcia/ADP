"""Peer-to-peer routing envelope carrying cycle-detection and TTL hop state."""

from pydantic import BaseModel, ConfigDict, Field


class ProximityEnvelope[InputT](BaseModel):
    """Immutable envelope passed between decentralized ProximityRouter peers."""

    model_config = ConfigDict(frozen=True)

    payload: InputT
    visited: tuple[str, ...] = ()
    ttl: int = Field(default=3, ge=0)
