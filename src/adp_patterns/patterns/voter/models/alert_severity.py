"""Alert severity classification enumeration for SOC threat triage."""

from enum import StrEnum


class AlertSeverity(StrEnum):
    """Standardized SOC alert severity levels ordered from lowest to highest."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
