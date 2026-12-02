"""Realistic Enterprise SaaS Deal Desk RFP fixtures for Pattern 07: Router."""

from adp_patterns.patterns.router.models import RFPRequest


def build_sample_deal_desk_requests() -> dict[str, RFPRequest]:
    """Return the four canonical Deal Desk RFP scenarios mapped by Router topology."""
    return {
        "direct": RFPRequest(
            request_id="RFP-2026-101",
            account_name="Northwind FinTech",
            deal_value_usd=320_000,
            requester_role="Director of Information Security",
            subject="SOC 2 Type II, EU Frankfurt Data Residency & KMS Key Attestation",
            body=(
                "Before finalizing our vendor security approval, Northwind FinTech requires "
                "your latest SOC 2 Type II audit report, written attestation of EU Frankfurt "
                "(eu-central-1) data residency with zero cross-region replication, and "
                "specifications for customer-managed KMS encryption keys."
            ),
            attachments=("northwind_sig_lite_2026.xlsx", "eu_data_residency_addendum.pdf"),
            urgency="high",
        ),
        "hierarchical": RFPRequest(
            request_id="RFP-2026-102",
            account_name="Globex Manufacturing",
            deal_value_usd=680_000,
            requester_role="VP of Global Procurement",
            subject="3-Year Enterprise Seat Ramp (500 -> 3,000) & 22% Volume Discount",
            body=(
                "Globex Manufacturing is consolidating onto a single enterprise platform. "
                "We request a 3-year phased seat ramp (Year 1: 500 seats, Year 2: 1,500 seats, "
                "Year 3: 3,000 seats) with a 22% multi-year volume discount off list price "
                "and a 5% annual renewal price-cap clause."
            ),
            attachments=("globex_3yr_commercial_schedule.xlsx",),
            urgency="standard",
        ),
        "ensemble": RFPRequest(
            request_id="RFP-2026-103",
            account_name="Apex Global Logistics",
            deal_value_usd=1_200_000,
            requester_role="Chief Procurement Officer",
            subject="4,000-Seat Enterprise Discount (28%) + Custom 3x Liability Cap MSA Redlines",
            body=(
                "To close our $1.2M ARR global rollout this quarter, Apex Global Logistics "
                "requires two linked concessions: (1) a 28% volume discount across 4,000 "
                "enterprise seats with quarterly true-up flexibility, and (2) custom MSA "
                "redlines raising the vendor aggregate liability cap to 3x annual fees "
                "alongside bespoke GDPR Data Processing Addendum clauses."
            ),
            attachments=("apex_commercial_term_sheet.pdf", "apex_msa_redlines_v3.docx"),
            urgency="critical",
        ),
        "proximity": RFPRequest(
            request_id="RFP-2026-104",
            account_name="Meridian Health Systems",
            deal_value_usd=540_000,
            requester_role="VP of Clinical Platform Engineering",
            subject="99.99% API Uptime SLA — Uncapped Consequential Damages & Indemnification",
            body=(
                "Although our engineering team initially routed this under the 99.99% API "
                "uptime SLA ticket, our General Counsel requires contract redlines removing "
                "the consequential damages exclusion and adding custom MSA indemnification "
                "language for any SLA breach affecting clinical scheduling workflows."
            ),
            attachments=("meridian_sla_legal_rider.docx",),
            urgency="high",
        ),
    }
