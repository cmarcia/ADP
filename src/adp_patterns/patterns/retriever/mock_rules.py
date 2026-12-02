"""Deterministic offline MockRule definitions for Pattern 05: Retriever."""

import json

from adp_patterns.core.models import MockRule


def build_retriever_mock_rules() -> tuple[MockRule, ...]:
    """Build deterministic mock rules exercising reranking, resampling, and grounding."""
    return (
        # ------------------------------------------------------------------
        # Stage 3 Reranker rules (retriever_rerank)
        # ------------------------------------------------------------------
        MockRule(
            task_tag="retriever_rerank",
            prompt_contains="Query: cold-chain",
            response_text=json.dumps(
                {
                    "judgments": [
                        {
                            "doc_id": "TARIFF-3004.90",
                            "relevance_score": 0.98,
                            "rationale": (
                                "Direct HS 3004.90 classification and 0% WTO pharma duty rule "
                                "for cold-chain biologics."
                            ),
                        },
                        {
                            "doc_id": "INCOTERM-CIF-2020",
                            "relevance_score": 0.95,
                            "rationale": (
                                "Specifies CIF 2020 risk transfer and Institute Cargo Clauses (A) "
                                "endorsement for cold-chain cargo."
                            ),
                        },
                        {
                            "doc_id": "COMPLIANCE-GDP-COLD",
                            "relevance_score": 0.91,
                            "rationale": (
                                "Defines EU GDP 2C-8C thermal logger and excursion quarantine "
                                "requirements."
                            ),
                        },
                    ]
                }
            ),
        ),
        MockRule(
            task_tag="retriever_rerank",
            prompt_contains="Query: UN3480",
            response_text=json.dumps(
                {
                    "judgments": [
                        {
                            "doc_id": "HAZMAT-UN3480",
                            "relevance_score": 0.99,
                            "rationale": (
                                "Exact UN3480 standalone lithium-ion battery IATA PI 965 and "
                                "IMDG segregation rule."
                            ),
                        },
                        {
                            "doc_id": "TARIFF-8507.60",
                            "relevance_score": 0.96,
                            "rationale": (
                                "Exact HS 8507.60 lithium-ion accumulator tariff classification "
                                "and EU 2.7% MFN duty."
                            ),
                        },
                        {
                            "doc_id": "PORT-NLRTM-2026",
                            "relevance_score": 0.93,
                            "rationale": (
                                "Exact Port of Rotterdam (NLRTM) congestion and 72-hour Class 9 "
                                "hazmat inspection backlog."
                            ),
                        },
                        {
                            "doc_id": "HAZMAT-UN3481",
                            "relevance_score": 0.28,
                            "rationale": (
                                "Near-neighbor distractor covering batteries in equipment "
                                "(UN3481), not standalone UN3480."
                            ),
                        },
                        {
                            "doc_id": "TARIFF-8507.20",
                            "relevance_score": 0.12,
                            "rationale": (
                                "Lead-acid battery schedule (HS 8507.20), not applicable to "
                                "lithium-ion HS 8507.60."
                            ),
                        },
                    ]
                }
            ),
        ),
        MockRule(
            task_tag="retriever_rerank",
            prompt_contains="Query: USLAX",
            response_text=json.dumps(
                {
                    "judgments": [
                        {
                            "doc_id": "PORT-USLAX-DEMURRAGE",
                            "relevance_score": 0.99,
                            "rationale": (
                                "Direct USLAX/USLGB demurrage tariff and FMC OSRA 2022 "
                                "carrier-rollover fee-waiver rule."
                            ),
                        },
                        {
                            "doc_id": "PORT-USLAX-REEFER",
                            "relevance_score": 0.96,
                            "rationale": (
                                "Direct San Pedro Bay reefer plug-in surcharge waiver policy "
                                "for carrier-fault rollovers."
                            ),
                        },
                        {
                            "doc_id": "COMPLIANCE-GDP-COLD",
                            "relevance_score": 0.55,
                            "rationale": (
                                "Supporting refrigerated thermal-monitoring protocol for "
                                "delayed reefer containers."
                            ),
                        },
                    ]
                }
            ),
        ),
        MockRule(
            task_tag="retriever_rerank",
            prompt_contains="Query: reefer box rolled at Long Beach",
            response_text=json.dumps(
                {
                    "judgments": [
                        {
                            "doc_id": "PORT-USLAX-DEMURRAGE",
                            "relevance_score": 0.72,
                            "rationale": (
                                "Partial match on Long Beach demurrage without explicit FMC "
                                "OSRA or USLAX port code terms."
                            ),
                        },
                        {
                            "doc_id": "PORT-USLAX-REEFER",
                            "relevance_score": 0.68,
                            "rationale": (
                                "Partial match on reefer rollover surcharge at San Pedro Bay."
                            ),
                        },
                        {
                            "doc_id": "PORT-DEHAM-2026",
                            "relevance_score": 0.35,
                            "rationale": "Unrelated European port dwell bulletin.",
                        },
                    ]
                }
            ),
        ),
        MockRule(
            task_tag="retriever_rerank",
            response_text=json.dumps(
                {
                    "judgments": [
                        {
                            "doc_id": "TARIFF-3004.90",
                            "relevance_score": 0.85,
                            "rationale": "Default high-confidence tariff match.",
                        },
                        {
                            "doc_id": "HAZMAT-UN3480",
                            "relevance_score": 0.82,
                            "rationale": "Default high-confidence hazmat match.",
                        },
                    ]
                }
            ),
        ),
        # ------------------------------------------------------------------
        # Active Resampling Relevance Evaluator (retriever_relevance_eval)
        # ------------------------------------------------------------------
        MockRule(
            task_tag="retriever_relevance_eval",
            prompt_contains="Long Beach",
            responses=(
                json.dumps(
                    {
                        "is_relevant": False,
                        "confidence": 0.42,
                        "missing_aspects": [
                            "Canonical UN/LOCODE port identifiers (USLAX / USLGB)",
                            "FMC OSRA 2022 demurrage and detention billing waiver rules",
                            "Carrier-fault reefer rollover plug-in surcharge policy",
                        ],
                        "reasoning": (
                            "Trial 1 query uses colloquial shipping jargon ('reefer box rolled') "
                            "and lacks canonical USLAX/USLGB port codes and FMC OSRA tariff terms "
                            "needed to confirm demurrage liability."
                        ),
                    }
                ),
                json.dumps(
                    {
                        "is_relevant": True,
                        "confidence": 0.96,
                        "missing_aspects": [],
                        "reasoning": (
                            "Reformulated query retrieved PORT-USLAX-DEMURRAGE and "
                            "PORT-USLAX-REEFER directly answering carrier-fault rollover "
                            "demurrage and reefer plug-in fee waivers under FMC OSRA 2022."
                        ),
                    }
                ),
            ),
        ),
        MockRule(
            task_tag="retriever_relevance_eval",
            prompt_contains="UN3480",
            response_text=json.dumps(
                {
                    "is_relevant": True,
                    "confidence": 0.97,
                    "missing_aspects": [],
                    "reasoning": (
                        "Retrieved HAZMAT-UN3480, TARIFF-8507.60, and PORT-NLRTM-2026 "
                        "directly covering UN3480, HS 8507.60, and Rotterdam congestion."
                    ),
                }
            ),
        ),
        MockRule(
            task_tag="retriever_relevance_eval",
            response_text=json.dumps(
                {
                    "is_relevant": True,
                    "confidence": 0.94,
                    "missing_aspects": [],
                    "reasoning": (
                        "Retrieved documents provide direct tariff, Incoterms, and "
                        "compliance evidence sufficient to ground the customs advisory."
                    ),
                }
            ),
        ),
        # ------------------------------------------------------------------
        # Active Resampling Query Reformulator (retriever_query_reformulate)
        # ------------------------------------------------------------------
        MockRule(
            task_tag="retriever_query_reformulate",
            prompt_contains="Long Beach",
            response_text=json.dumps(
                {
                    "reformulated_query": (
                        "USLAX USLGB demurrage detention free time FMC OSRA 2022 "
                        "carrier rollover reefer plug-in surcharge waiver tariff"
                    ),
                    "rationale": (
                        "Translate colloquial jargon ('reefer box rolled at Long Beach') "
                        "into canonical port UN/LOCODEs (USLAX/USLGB) and FMC OSRA 2022 "
                        "demurrage/detention tariff terminology."
                    ),
                    "added_terms": [
                        "USLAX",
                        "USLGB",
                        "FMC OSRA 2022",
                        "detention free time",
                        "reefer plug-in surcharge",
                    ],
                }
            ),
        ),
        MockRule(
            task_tag="retriever_query_reformulate",
            response_text=json.dumps(
                {
                    "reformulated_query": (
                        "HS 8507.60 UN3480 lithium-ion Rotterdam NLRTM terminal congestion"
                    ),
                    "rationale": (
                        "Expand underspecified query with canonical HS code, UN hazmat number, "
                        "and UN/LOCODE port identifier."
                    ),
                    "added_terms": ["HS 8507.60", "UN3480", "NLRTM"],
                }
            ),
        ),
        # ------------------------------------------------------------------
        # Grounded Customs Advisory Synthesis (retriever_customs_advisory)
        # ------------------------------------------------------------------
        MockRule(
            task_tag="retriever_customs_advisory",
            prompt_contains="Operator Query: cold-chain",
            response_text=json.dumps(
                {
                    "hs_code": "3004.90",
                    "duty_and_tariff_summary": (
                        "Cold-chain pharmaceutical biologics classify under HS 3004.90 with "
                        "0.0% WTO Pharmaceutical Agreement MFN duty upon EU GDP certificate "
                        "and Certificate of Analysis presentation."
                    ),
                    "hazmat_and_compliance_notes": [
                        "Maintain continuous calibrated 2C-8C thermal logger telemetry from "
                        "stuffing to customs release; excursions >8C over 30 min require "
                        "quarantine and QP release (COMPLIANCE-GDP-COLD).",
                        "Under Incoterms 2020 CIF, risk transfers at origin loading; buyer "
                        "should require Institute Cargo Clauses (A) with reefer breakdown "
                        "endorsement (INCOTERM-CIF-2020).",
                    ],
                    "port_disruption_alerts": [
                        "No active destination port closure cited; pre-validate EU GDP "
                        "documentation to prevent customs cold-storage hold."
                    ],
                    "recommended_actions": [
                        "Attach EU GDP certificate and Certificate of Analysis to customs entry "
                        "under HS 3004.90.",
                        "Upgrade CIF marine policy from Clause (C) to Clause (A) with reefer "
                        "machinery endorsement.",
                    ],
                    "cited_doc_ids": [
                        "TARIFF-3004.90",
                        "INCOTERM-CIF-2020",
                        "COMPLIANCE-GDP-COLD",
                    ],
                    "confidence": 0.96,
                }
            ),
        ),
        MockRule(
            task_tag="retriever_customs_advisory",
            prompt_contains="Operator Query: UN3480",
            response_text=json.dumps(
                {
                    "hs_code": "8507.60",
                    "duty_and_tariff_summary": (
                        "Standalone lithium-ion battery modules classify under HS 8507.60 "
                        "(2.7% EU TARIC MFN duty) and require EU Battery Regulation passport "
                        "serials plus UN 38.3 test summaries on the commercial invoice."
                    ),
                    "hazmat_and_compliance_notes": [
                        "Classify as Class 9 Dangerous Goods UN3480 (not UN3481): IMDG SP 376 "
                        "requires DGD, Class 9 placarding, and on-deck away-from-heat stowage "
                        "(HAZMAT-UN3480).",
                        "If expedited by air, Cargo Aircraft Only under IATA PI 965 at <=30% "
                        "state of charge is mandatory (HAZMAT-UN3480).",
                    ],
                    "port_disruption_alerts": [
                        "Port of Rotterdam (NLRTM) reports 4.5-day berth anchorage delays and "
                        "a 72-hour customs inspection queue for Class 9 UN3480 cargo "
                        "(PORT-NLRTM-2026)."
                    ],
                    "recommended_actions": [
                        "Pre-lodge ICS2 ENS filings 48 hours prior to NLRTM arrival and book "
                        "inland barge slots early.",
                        "Verify UN3480 DGD, UN 38.3 summary, and HS 8507.60 invoice alignment.",
                    ],
                    "cited_doc_ids": [
                        "HAZMAT-UN3480",
                        "TARIFF-8507.60",
                        "PORT-NLRTM-2026",
                    ],
                    "confidence": 0.98,
                }
            ),
        ),
        MockRule(
            task_tag="retriever_customs_advisory",
            prompt_contains="Operator Query: reefer box rolled at Long Beach",
            response_text=json.dumps(
                {
                    "hs_code": "N/A (Port Demurrage & Tariff Dispute)",
                    "duty_and_tariff_summary": (
                        "Under FMC OSRA 2022 Incentive Principle rules at San Pedro Bay "
                        "(USLAX / USLGB), you do NOT owe demurrage ($265/day after 2-day "
                        "reefer free time) or reefer plug-in surcharges ($115/day) when the "
                        "container was rolled due to ocean carrier fault."
                    ),
                    "hazmat_and_compliance_notes": [
                        "Carrier-fault rollover waives reefer electrical plug-in surcharges "
                        "provided the shipper met the original ERD and port cut-off "
                        "(PORT-USLAX-REEFER).",
                        "Preserve continuous reefer thermal logs during terminal dwell to "
                        "protect cold-chain integrity (COMPLIANCE-GDP-COLD).",
                    ],
                    "port_disruption_alerts": [
                        "San Pedro Bay (USLAX / USLGB) import reefer free time is strictly "
                        "2 business days before $265/day tier-1 demurrage unless waived under "
                        "OSRA 2022 (PORT-USLAX-DEMURRAGE)."
                    ],
                    "recommended_actions": [
                        "File a written FMC OSRA 2022 demurrage/detention fee-waiver dispute "
                        "within 30 days attaching the carrier rollover notice and terminal "
                        "appointment screenshots.",
                        "Confirm written carrier confirmation waiving the $115/day reefer "
                        "plug-in surcharge until the replacement vessel loads.",
                    ],
                    "cited_doc_ids": [
                        "PORT-USLAX-DEMURRAGE",
                        "PORT-USLAX-REEFER",
                    ],
                    "confidence": 0.95,
                }
            ),
        ),
        MockRule(
            task_tag="retriever_customs_advisory",
            response_text=json.dumps(
                {
                    "hs_code": "8507.60",
                    "duty_and_tariff_summary": (
                        "General logistics advisory grounded in retrieved customs and port "
                        "compliance records."
                    ),
                    "hazmat_and_compliance_notes": [
                        "Verify regulatory classification against retrieved tariff records."
                    ],
                    "port_disruption_alerts": [
                        "Monitor destination terminal congestion notices prior to dispatch."
                    ],
                    "recommended_actions": [
                        "Confirm commercial invoice codes and port pre-lodgement deadlines."
                    ],
                    "cited_doc_ids": ["TARIFF-8507.60"],
                    "confidence": 0.85,
                }
            ),
        ),
    )
