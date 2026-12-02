"""Structured vote emitted by a single SOC triage analyst invocation."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.voter.models.alert_severity import AlertSeverity
from adp_patterns.patterns.voter.models.containment_action import ContainmentAction


class AlertVote(BaseModel):
    """Individual analyst classification vote on severity and containment."""

    model_config = ConfigDict(frozen=True)

    severity: AlertSeverity
    recommended_action: ContainmentAction
    rationale: str
    key_indicators: tuple[str, ...] = ()
