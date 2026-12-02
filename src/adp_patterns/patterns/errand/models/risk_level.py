"""Risk severity classification for pull request triage."""

from enum import StrEnum


class RiskLevel(StrEnum):
    """Ordered risk severity levels for PR security and release readiness."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
