"""Curated 14-document Global Logistics, Customs, Hazmat, and Port Advisory corpus."""

from adp_patterns.patterns.retriever.models import DocumentCategory, KnowledgeDocument


def build_logistics_corpus() -> tuple[KnowledgeDocument, ...]:
    """Return 14 curated logistics, customs tariff, hazmat, and port bulletin documents."""
    return (
        KnowledgeDocument(
            doc_id="TARIFF-3004.90",
            title="HS 3004.90 Cold-Chain Pharmaceutical Biologics & Insulin Tariff Classification",
            category=DocumentCategory.HS_TARIFF,
            metadata={
                "hs_code": "3004.90",
                "region": "EU",
                "cargo_type": "pharma_cold_chain",
            },
            content=(
                "Medicaments consisting of mixed or unmixed cold-chain pharmaceutical biologics "
                "and temperature-controlled insulin doses put up in measured doses classify under "
                "HS 3004.90. WTO Pharmaceutical Agreement duty rate is 0.0% MFN upon presentation "
                "of a valid EU Good Distribution Practice (GDP) certificate and Certificate of "
                "Analysis at customs clearance."
            ),
        ),
        KnowledgeDocument(
            doc_id="INCOTERM-CIF-2020",
            title="Incoterms 2020 CIF Risk Transfer & Cold-Chain Marine Insurance Obligations",
            category=DocumentCategory.INCOTERMS,
            metadata={"incoterms": "CIF", "version": "2020"},
            content=(
                "Under Incoterms 2020 CIF (Cost, Insurance and Freight), the seller contracts "
                "and pays for ocean carriage and minimum Institute Cargo Clauses (C) insurance "
                "to the named destination port, but risk of cargo loss or temperature excursion "
                "transfers to the buyer the moment goods are loaded on board at the origin port. "
                "For cold-chain pharmaceuticals, buyers must explicitly negotiate Institute "
                "Cargo Clauses (A) with refrigerated-machinery breakdown endorsement."
            ),
        ),
        KnowledgeDocument(
            doc_id="COMPLIANCE-GDP-COLD",
            title="EU GDP Cold-Chain Temperature Excursion & Reefer Monitoring Protocol",
            category=DocumentCategory.TRADE_COMPLIANCE,
            metadata={"region": "EU", "cargo_type": "pharma_cold_chain"},
            content=(
                "Cold-chain pharmaceutical consignments entering European Union ports require "
                "continuous calibrated 2C-8C thermal data-logger telemetry from origin stuffing "
                "to customs release. Any excursion above 8C exceeding 30 minutes mandates "
                "quarantine hold and Qualified Person (QP) stability release prior to distribution."
            ),
        ),
        KnowledgeDocument(
            doc_id="HAZMAT-UN3480",
            title="UN3480 Standalone Lithium-Ion Batteries - IATA PI 965 & IMDG Segregation",
            category=DocumentCategory.HAZMAT,
            metadata={"un_number": "UN3480", "hs_code": "8507.60", "mode": "air_ocean"},
            content=(
                "Standalone lithium-ion battery cells and modules shipped separately from "
                "equipment are classified as Class 9 Dangerous Goods under UN3480. Air cargo "
                "is restricted to Cargo Aircraft Only (CAO) under IATA Packing Instruction 965 "
                "Section IA/IB at <=30% state of charge. Ocean freight under IMDG Code SP 376 "
                "requires Class 9 placarding, Dangerous Goods Declaration (DGD), and on-deck "
                "away-from-heat-source stowage."
            ),
        ),
        KnowledgeDocument(
            doc_id="HAZMAT-UN3481",
            title="UN3481 Lithium-Ion Batteries Packed With or Contained in Equipment",
            category=DocumentCategory.HAZMAT,
            metadata={"un_number": "UN3481", "mode": "air_ocean"},
            content=(
                "Lithium-ion batteries packed with or installed inside host electronic equipment "
                "classify under UN3481. Air shipments follow IATA PI 966 or PI 967 and remain "
                "eligible for passenger aircraft when watt-hour ratings stay below 100 Wh per "
                "battery and short-circuit protection is verified."
            ),
        ),
        KnowledgeDocument(
            doc_id="TARIFF-8507.60",
            title="HS 8507.60 Lithium-Ion Electric Accumulators Customs Classification Ruling",
            category=DocumentCategory.HS_TARIFF,
            metadata={"hs_code": "8507.60", "region": "GLOBAL"},
            content=(
                "Rechargeable lithium-ion battery modules and industrial energy-storage packs "
                "classify under HS 8507.60. EU TARIC third-country MFN duty is 2.7%, and "
                "importers must declare EU Battery Regulation passport serials and UN 38.3 "
                "transport test summaries on the customs commercial invoice."
            ),
        ),
        KnowledgeDocument(
            doc_id="TARIFF-8507.20",
            title="HS 8507.20 Lead-Acid Stationary Storage Batteries Tariff Schedule",
            category=DocumentCategory.HS_TARIFF,
            metadata={"hs_code": "8507.20", "region": "GLOBAL"},
            content=(
                "Non-automotive lead-acid accumulators used in backup UPS installations "
                "classify under HS 8507.20. Shipments require wet-battery spillable or "
                "non-spillable IMDG UN2794 or UN2800 markings and carry a 3.7% EU MFN duty rate."
            ),
        ),
        KnowledgeDocument(
            doc_id="PORT-NLRTM-2026",
            title="Port of Rotterdam (NLRTM) Europort Berth Congestion & Hazmat Backlog",
            category=DocumentCategory.PORT_ADVISORY,
            metadata={"port_code": "NLRTM", "region": "EU"},
            content=(
                "Port of Rotterdam (NLRTM) Maasvlakte II and Europort deep-sea terminals "
                "report 4.5-day vessel anchorage delays and a 72-hour customs inspection queue "
                "for Class 9 dangerous goods containers including UN3480 lithium-ion cargo. "
                "Forwarders should pre-lodge ICS2 ENS filings 48 hours early and book barge "
                "slots to avoid terminal storage escalation."
            ),
        ),
        KnowledgeDocument(
            doc_id="PORT-DEHAM-2026",
            title="Port of Hamburg (DEHAM) Rail Hinterland Strike & Dwell Time Advisory",
            category=DocumentCategory.PORT_ADVISORY,
            metadata={"port_code": "DEHAM", "region": "EU"},
            content=(
                "Port of Hamburg (DEHAM) Altenwerder and Burchardkai terminals face intermittent "
                "rail-shuttle disruptions causing 3-day inland container dwell increases. "
                "Trucking gates remain operational for pre-booked slots."
            ),
        ),
        KnowledgeDocument(
            doc_id="PORT-USLAX-DEMURRAGE",
            title=(
                "Port of Los Angeles / Long Beach (USLAX / USLGB) "
                "Demurrage & FMC OSRA 2022 Rules"
            ),
            category=DocumentCategory.PORT_ADVISORY,
            metadata={"port_code": "USLAX", "region": "US"},
            content=(
                "At San Pedro Bay terminals (Port of Los Angeles USLAX and Port of Long Beach "
                "USLGB), import reefers receive 2 business days of free time before demurrage "
                "accrues ($265/day tier 1). Under the US Federal Maritime Commission (FMC) "
                "Ocean Shipping Reform Act (OSRA 2022) Incentive Principle, ocean carriers and "
                "marine terminals MAY NOT assess demurrage or detention charges when a container "
                "was rolled by the carrier or when no pickup appointment is available. Shippers "
                "must submit a written OSRA fee-waiver dispute with carrier rollover notice and "
                "terminal appointment screenshots within 30 days."
            ),
        ),
        KnowledgeDocument(
            doc_id="PORT-USLAX-REEFER",
            title=(
                "San Pedro Bay (USLAX / USLGB) Reefer Plug-In Surcharge & "
                "Carrier Rollover Policy"
            ),
            category=DocumentCategory.PORT_ADVISORY,
            metadata={"port_code": "USLAX", "region": "US"},
            content=(
                "When an ocean carrier rolls a booked refrigerated container (reefer) at USLAX "
                "or USLGB due to vessel overbooking or blank sailing, carrier-fault rollover "
                "provisions waive reefer electrical plug-in and monitoring surcharges ($115/day) "
                "until the replacement vessel loads, provided the shipper met the original "
                "earliest return date (ERD) and port cut-off."
            ),
        ),
        KnowledgeDocument(
            doc_id="PORT-EGPSD-SUEZ",
            title="Suez Canal (EGPSD) Red Sea Transit Suspension & Cape of Good Hope Rerouting",
            category=DocumentCategory.PORT_ADVISORY,
            metadata={"port_code": "EGPSD", "region": "MENA"},
            content=(
                "Major Asia-Europe liner alliances continue suspending Suez Canal (EGPSD) Red "
                "Sea transits and routing vessels around the Cape of Good Hope, adding 10 to 14 "
                "days to Shanghai-to-Rotterdam transit times and triggering Emergency Contingency "
                "Surcharges (ECS) of $450-$800 per TEU."
            ),
        ),
        KnowledgeDocument(
            doc_id="COMPLIANCE-SEC301-BAT",
            title="US Section 301 Tariff Surcharge Schedule on Lithium-Ion Batteries",
            category=DocumentCategory.TRADE_COMPLIANCE,
            metadata={"hs_code": "8507.60", "region": "US"},
            content=(
                "US imports of China-origin lithium-ion electric vehicle and non-EV battery "
                "packs under HS 8507.60 are subject to Section 301 List 4A additional ad valorem "
                "tariffs of 25%, stacked atop the 3.4% base Column 1 MFN duty rate."
            ),
        ),
        KnowledgeDocument(
            doc_id="COMPLIANCE-EU-CBAM",
            title="EU CBAM Embedded Emissions Reporting & US ISF 10+2 Filing Penalties",
            category=DocumentCategory.TRADE_COMPLIANCE,
            metadata={"region": "EU"},
            content=(
                "Importers bringing CBAM-covered iron, steel, or aluminum goods into the EU "
                "must file quarterly embedded-emissions reports via the CBAM Transitional "
                "Registry. Separately, US ocean imports require Importer Security Filing "
                "(ISF 10+2) transmission at least 24 hours prior to vessel lading or face "
                "CBP liquidated damages of $5,000 per violation."
            ),
        ),
    )
