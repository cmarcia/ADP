"""Binary criterion assessment emitted by a Resampler assessor element."""

from pydantic import BaseModel, ConfigDict


class CriterionAssessment(BaseModel):
    """Structured pass/fail verdict produced by an independent criterion assessor."""

    model_config = ConfigDict(frozen=True)

    passed: bool
    failed_criteria: tuple[str, ...] = ()
    reason: str = ""
