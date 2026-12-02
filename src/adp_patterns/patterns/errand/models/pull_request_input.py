"""Input model representing a pull request submitted for automated triage."""

from pydantic import BaseModel, ConfigDict, Field


class PullRequestInput(BaseModel):
    """Raw pull request context fed into the PR triage Errand pipeline."""

    model_config = ConfigDict(frozen=True)

    pr_number: int = Field(gt=0)
    title: str = Field(min_length=1)
    author: str = Field(min_length=1)
    description: str
    diff: str = Field(min_length=1)
    review_comments: tuple[str, ...] = ()
