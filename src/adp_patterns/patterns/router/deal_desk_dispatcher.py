"""End-to-end DealDeskDispatcher orchestrating all four Chapter 9 Router topologies."""

import asyncio
from collections.abc import Mapping

from adp_patterns.core.element import Element
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.ensemble_rfp_reconciler import EnsembleRFPReconciler
from adp_patterns.patterns.router.ensemble_router import EnsembleRouter
from adp_patterns.patterns.router.legal_msa_specialist import LegalMSASpecialist
from adp_patterns.patterns.router.models import (
    DealDeskDispatchReport,
    DealDeskDomain,
    ProximityEnvelope,
    ReconciledRFPResponse,
    RFPRequest,
    SpecialistResponse,
)
from adp_patterns.patterns.router.multi_layered_router import MultiLayeredRouter
from adp_patterns.patterns.router.pricing_desk_specialist import PricingDeskSpecialist
from adp_patterns.patterns.router.proximity_router import ProximityRouter
from adp_patterns.patterns.router.ranked_route_selector_element import (
    RankedRouteSelectorElement,
)
from adp_patterns.patterns.router.route_selector_element import RouteSelectorElement
from adp_patterns.patterns.router.router import Router
from adp_patterns.patterns.router.security_questionnaire_specialist import (
    SecurityQuestionnaireSpecialist,
)
from adp_patterns.patterns.router.solutions_architect_specialist import (
    SolutionsArchitectSpecialist,
)

DOMAIN_DESCRIPTIONS: dict[str, str] = {
    DealDeskDomain.PRICING_DESK.value: (
        "Multi-year seat ramps, volume discounts, renewal price caps, and ARR margin floors."
    ),
    DealDeskDomain.SECURITY_QUESTIONNAIRE.value: (
        "SOC 2 Type II, ISO 27001, data residency attestations, and KMS encryption reviews."
    ),
    DealDeskDomain.LEGAL_MSA.value: (
        "MSA redlines, liability caps, consequential damages, indemnification, and GDPR DPA."
    ),
    DealDeskDomain.SOLUTIONS_ARCHITECT.value: (
        "SSO/SAML federation, VPC peering, API throughput architecture, and deployment specs."
    ),
}


class DealDeskDispatcher(Element[Mapping[str, RFPRequest], DealDeskDispatchReport]):
    """Orchestrates Standard, Multi-Layered, Ensemble, and Proximity routers concurrently."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        ensemble_top_k: int = 2,
        proximity_ttl: int = 3,
        name: str = "deal_desk_dispatcher",
    ) -> None:
        super().__init__(name=name)
        self.proximity_ttl = proximity_ttl

        pricing = PricingDeskSpecialist(llm_client)
        security = SecurityQuestionnaireSpecialist(llm_client)
        legal = LegalMSASpecialist(llm_client)
        solutions = SolutionsArchitectSpecialist(llm_client)

        self._specialists: dict[str, Element[RFPRequest, SpecialistResponse]] = {
            DealDeskDomain.PRICING_DESK.value: pricing,
            DealDeskDomain.SECURITY_QUESTIONNAIRE.value: security,
            DealDeskDomain.LEGAL_MSA.value: legal,
            DealDeskDomain.SOLUTIONS_ARCHITECT.value: solutions,
        }

        # Topology 1: Standard flat Router
        self.direct_router: Router[RFPRequest, SpecialistResponse] = Router(
            name="direct_deal_desk_router",
            selector=RouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="direct_route_selector",
                task_tag="router_direct_selector",
            ),
            sub_agents=self._specialists,
        )

        # Topology 2: Multi-Layered Composite Router (Coarse -> Fine)
        commercial_router: MultiLayeredRouter[RFPRequest, SpecialistResponse] = (
            MultiLayeredRouter(
                name="commercial_router",
                selector=RouteSelectorElement(
                    llm_client,
                    allowed_routes={
                        DealDeskDomain.PRICING_DESK.value: DOMAIN_DESCRIPTIONS[
                            DealDeskDomain.PRICING_DESK.value
                        ],
                        DealDeskDomain.SOLUTIONS_ARCHITECT.value: DOMAIN_DESCRIPTIONS[
                            DealDeskDomain.SOLUTIONS_ARCHITECT.value
                        ],
                    },
                    name="commercial_route_selector",
                    task_tag="router_l2_commercial_selector",
                ),
                routes={
                    DealDeskDomain.PRICING_DESK.value: pricing,
                    DealDeskDomain.SOLUTIONS_ARCHITECT.value: solutions,
                },
            )
        )
        compliance_legal_router: MultiLayeredRouter[RFPRequest, SpecialistResponse] = (
            MultiLayeredRouter(
                name="compliance_legal_router",
                selector=RouteSelectorElement(
                    llm_client,
                    allowed_routes={
                        DealDeskDomain.SECURITY_QUESTIONNAIRE.value: DOMAIN_DESCRIPTIONS[
                            DealDeskDomain.SECURITY_QUESTIONNAIRE.value
                        ],
                        DealDeskDomain.LEGAL_MSA.value: DOMAIN_DESCRIPTIONS[
                            DealDeskDomain.LEGAL_MSA.value
                        ],
                    },
                    name="compliance_legal_route_selector",
                    task_tag="router_l2_compliance_selector",
                ),
                routes={
                    DealDeskDomain.SECURITY_QUESTIONNAIRE.value: security,
                    DealDeskDomain.LEGAL_MSA.value: legal,
                },
            )
        )
        self.hierarchical_router: MultiLayeredRouter[RFPRequest, SpecialistResponse] = (
            MultiLayeredRouter(
                name="global_deal_desk_router",
                selector=RouteSelectorElement(
                    llm_client,
                    allowed_routes={
                        "commercial": (
                            "Pricing desk discounts, seat ramps, and technical pre-sales "
                            "solutions architecture."
                        ),
                        "compliance_legal": (
                            "InfoSec security questionnaires, compliance attestations, "
                            "and legal MSA contract redlines."
                        ),
                    },
                    name="global_route_selector",
                    task_tag="router_l1_selector",
                ),
                routes={
                    "commercial": commercial_router,
                    "compliance_legal": compliance_legal_router,
                },
            )
        )

        # Topology 3: Top-K Parallel EnsembleRouter + Reconciler
        self.ensemble_router: EnsembleRouter[
            RFPRequest, SpecialistResponse, ReconciledRFPResponse
        ] = EnsembleRouter(
            name="ensemble_deal_desk_router",
            selector=RankedRouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="ensemble_route_ranker",
                task_tag="router_ensemble_ranker",
            ),
            sub_agents=self._specialists,
            reconciler=EnsembleRFPReconciler(llm_client),
            top_k=ensemble_top_k,
        )

        # Topology 4: Decentralized ProximityRouter peer mesh
        sa_node: ProximityRouter[RFPRequest, SpecialistResponse] = ProximityRouter(
            name="proximity_solutions_architect",
            node_key=DealDeskDomain.SOLUTIONS_ARCHITECT.value,
            selector=RouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="proximity_sa_selector",
                task_tag="router_proximity_solutions_architect",
            ),
            local_agent=solutions,
        )
        legal_node: ProximityRouter[RFPRequest, SpecialistResponse] = ProximityRouter(
            name="proximity_legal_msa",
            node_key=DealDeskDomain.LEGAL_MSA.value,
            selector=RouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="proximity_legal_selector",
                task_tag="router_proximity_legal_msa",
            ),
            local_agent=legal,
        )
        pricing_node: ProximityRouter[RFPRequest, SpecialistResponse] = ProximityRouter(
            name="proximity_pricing_desk",
            node_key=DealDeskDomain.PRICING_DESK.value,
            selector=RouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="proximity_pricing_selector",
                task_tag="router_proximity_pricing_desk",
            ),
            local_agent=pricing,
        )
        security_node: ProximityRouter[RFPRequest, SpecialistResponse] = ProximityRouter(
            name="proximity_security_questionnaire",
            node_key=DealDeskDomain.SECURITY_QUESTIONNAIRE.value,
            selector=RouteSelectorElement(
                llm_client,
                allowed_routes=DOMAIN_DESCRIPTIONS,
                name="proximity_security_selector",
                task_tag="router_proximity_security_questionnaire",
            ),
            local_agent=security,
        )

        sa_node.add_neighbor(legal_node, bidirectional=True)
        sa_node.add_neighbor(pricing_node, bidirectional=True)
        sa_node.add_neighbor(security_node, bidirectional=True)
        legal_node.add_neighbor(pricing_node, bidirectional=True)
        legal_node.add_neighbor(security_node, bidirectional=True)
        pricing_node.add_neighbor(security_node, bidirectional=True)

        self.proximity_nodes: dict[
            str, ProximityRouter[RFPRequest, SpecialistResponse]
        ] = {
            DealDeskDomain.SOLUTIONS_ARCHITECT.value: sa_node,
            DealDeskDomain.LEGAL_MSA.value: legal_node,
            DealDeskDomain.PRICING_DESK.value: pricing_node,
            DealDeskDomain.SECURITY_QUESTIONNAIRE.value: security_node,
        }
        self.proximity_entry_node = sa_node

    async def run(
        self,
        input_data: Mapping[str, RFPRequest],
    ) -> DealDeskDispatchReport:
        """Execute all four Router topologies concurrently and return a consolidated report."""
        required_keys = ("direct", "hierarchical", "ensemble", "proximity")
        missing = [key for key in required_keys if key not in input_data]
        if missing:
            raise ValueError(
                f"DealDeskDispatcher requires request keys {required_keys}; missing {missing}."
            )

        proximity_envelope = ProximityEnvelope[RFPRequest](
            payload=input_data["proximity"],
            visited=(),
            ttl=self.proximity_ttl,
        )

        (
            direct_result,
            hierarchical_result,
            ensemble_result,
            proximity_result,
        ) = await asyncio.gather(
            self.direct_router.run(input_data["direct"]),
            self.hierarchical_router.run(input_data["hierarchical"]),
            self.ensemble_router.run(input_data["ensemble"]),
            self.proximity_entry_node.run(proximity_envelope),
        )

        return DealDeskDispatchReport(
            direct_dispatch=direct_result,
            hierarchical_dispatch=hierarchical_result,
            ensemble_dispatch=ensemble_result,
            proximity_dispatch=proximity_result,
        )
