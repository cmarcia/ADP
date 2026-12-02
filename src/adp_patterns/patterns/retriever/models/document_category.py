"""Document category enumeration for the logistics and trade compliance corpus."""

from enum import StrEnum


class DocumentCategory(StrEnum):
    """High-level regulatory and operational categories in the logistics knowledge base."""

    HS_TARIFF = "hs_tariff"
    HAZMAT = "hazmat"
    PORT_ADVISORY = "port_advisory"
    TRADE_COMPLIANCE = "trade_compliance"
    INCOTERMS = "incoterms"
    TELEMETRY = "telemetry"
    RUNBOOK = "runbook"
