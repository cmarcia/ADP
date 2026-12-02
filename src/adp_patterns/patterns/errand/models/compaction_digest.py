"""Compact digest produced by CompactionErrand from a noisy discussion thread."""

from pydantic import BaseModel, ConfigDict, Field


class CompactionDigest(BaseModel):
    """High-signal summary discarding conversational noise from review threads."""

    model_config = ConfigDict(frozen=True)

    decisions: tuple[str, ...] = ()
    open_questions: tuple[str, ...] = ()
    action_items: tuple[str, ...] = ()
    summary: str = Field(min_length=1)
