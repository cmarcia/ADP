"""Domain-specific analysis finding emitted by a divergent specialist element."""

from pydantic import BaseModel, ConfigDict


class SpecialistFinding(BaseModel):
    """Non-overlapping analytical finding from a loose-ensemble specialist."""

    model_config = ConfigDict(frozen=True)

    specialist_name: str
    domain: str
    summary: str
    critical_flags: tuple[str, ...] = ()
    recommended_actions: tuple[str, ...] = ()
