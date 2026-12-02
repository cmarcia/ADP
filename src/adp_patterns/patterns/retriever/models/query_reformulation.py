"""Immutable query reformulation produced by QueryReformulatorElement."""

from pydantic import BaseModel, ConfigDict, Field


class QueryReformulation(BaseModel):
    """Structured rewritten query targeting missing regulatory or operational signals."""

    model_config = ConfigDict(frozen=True)

    reformulated_query: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    added_terms: tuple[str, ...] = Field(default_factory=tuple)
