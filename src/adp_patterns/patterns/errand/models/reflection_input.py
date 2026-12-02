"""Input envelope for ReflectionErrand verification."""

from pydantic import BaseModel, ConfigDict, Field


class ReflectionInput(BaseModel):
    """Bundles a candidate artifact, source ground truth, and acceptance criteria."""

    model_config = ConfigDict(frozen=True)

    candidate_output: str = Field(min_length=1)
    source_context: str = Field(min_length=1)
    criteria: tuple[str, ...] = Field(min_length=1)
