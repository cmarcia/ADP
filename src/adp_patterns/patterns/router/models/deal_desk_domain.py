"""Domain taxonomy for Enterprise SaaS Deal Desk specialists."""

from enum import StrEnum


class DealDeskDomain(StrEnum):
    """Canonical specialist domains inside the Enterprise SaaS Deal Desk."""

    PRICING_DESK = "pricing_desk"
    SECURITY_QUESTIONNAIRE = "security_questionnaire"
    LEGAL_MSA = "legal_msa"
    SOLUTIONS_ARCHITECT = "solutions_architect"
