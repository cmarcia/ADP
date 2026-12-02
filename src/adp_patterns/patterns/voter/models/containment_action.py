"""Automated or human-in-the-loop containment action enumeration."""

from enum import StrEnum


class ContainmentAction(StrEnum):
    """Operational response actions recommended by SOC triage analysts."""

    MONITOR = "monitor"
    REVOKE_CREDENTIALS = "revoke_credentials"
    BLOCK_EGRESS = "block_egress"
    ISOLATE_HOST = "isolate_host"
    ESCALATE_HUMAN = "escalate_human"
