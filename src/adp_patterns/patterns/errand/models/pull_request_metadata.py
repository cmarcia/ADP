"""Structured metadata extracted from a pull request diff and description."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PullRequestMetadata(BaseModel):
    """Strongly typed metadata emitted by StructuredExtractionErrand."""

    model_config = ConfigDict(frozen=True)

    change_type: Literal["feature", "bugfix", "security", "refactor", "chore"]
    affected_components: tuple[str, ...] = Field(min_length=1)
    breaking_change: bool
    migration_required: bool
    technical_summary: str = Field(min_length=1)
