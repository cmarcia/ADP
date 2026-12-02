"""Single-target routing classification decision."""

from pydantic import BaseModel, ConfigDict, Field


class RouteDecision(BaseModel):
    """Structured classification emitted by a single-target router selector."""

    model_config = ConfigDict(frozen=True)

    target_key: str
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
