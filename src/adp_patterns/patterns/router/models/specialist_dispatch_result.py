"""Individual specialist execution record inside an EnsembleRouter run."""

from pydantic import BaseModel, ConfigDict, Field


class SpecialistDispatchResult[OutputT](BaseModel):
    """Captures one specialist's rank, route key, and typed output."""

    model_config = ConfigDict(frozen=True)

    route_key: str
    rank: int = Field(ge=1)
    output: OutputT
