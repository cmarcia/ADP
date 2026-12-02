"""Pattern 07: Router — Enterprise SaaS RevOps / Deal Desk RFP Dispatcher."""

from adp_patterns.patterns.router.deal_desk_dispatcher import DealDeskDispatcher
from adp_patterns.patterns.router.ensemble_rfp_reconciler import EnsembleRFPReconciler
from adp_patterns.patterns.router.ensemble_router import EnsembleRouter
from adp_patterns.patterns.router.legal_msa_specialist import LegalMSASpecialist
from adp_patterns.patterns.router.mock_rules import build_router_mock_rules
from adp_patterns.patterns.router.models import (
    DealDeskDispatchReport,
    DealDeskDomain,
    EnsembleRouteResult,
    ProximityEnvelope,
    ProximityRouteResult,
    RankedRouteDecision,
    ReconciledRFPResponse,
    RFPRequest,
    RouteDecision,
    RoutedResponse,
    SpecialistDispatchResult,
    SpecialistResponse,
)
from adp_patterns.patterns.router.multi_layered_router import MultiLayeredRouter
from adp_patterns.patterns.router.pricing_desk_specialist import PricingDeskSpecialist
from adp_patterns.patterns.router.proximity_router import ProximityRouter
from adp_patterns.patterns.router.ranked_route_selector_element import (
    RankedRouteSelectorElement,
)
from adp_patterns.patterns.router.rfp_fixtures import build_sample_deal_desk_requests
from adp_patterns.patterns.router.route_selector_element import RouteSelectorElement
from adp_patterns.patterns.router.router import Router
from adp_patterns.patterns.router.routing_cycle_error import RoutingCycleError
from adp_patterns.patterns.router.routing_ttl_exceeded_error import (
    RoutingTTLExceededError,
)
from adp_patterns.patterns.router.security_questionnaire_specialist import (
    SecurityQuestionnaireSpecialist,
)
from adp_patterns.patterns.router.solutions_architect_specialist import (
    SolutionsArchitectSpecialist,
)
from adp_patterns.patterns.router.unknown_route_error import UnknownRouteError

__all__ = [
    "DealDeskDispatchReport",
    "DealDeskDispatcher",
    "DealDeskDomain",
    "EnsembleRFPReconciler",
    "EnsembleRouteResult",
    "EnsembleRouter",
    "LegalMSASpecialist",
    "MultiLayeredRouter",
    "PricingDeskSpecialist",
    "ProximityEnvelope",
    "ProximityRouteResult",
    "ProximityRouter",
    "RFPRequest",
    "RankedRouteDecision",
    "RankedRouteSelectorElement",
    "ReconciledRFPResponse",
    "RouteDecision",
    "RouteSelectorElement",
    "RoutedResponse",
    "Router",
    "RoutingCycleError",
    "RoutingTTLExceededError",
    "SecurityQuestionnaireSpecialist",
    "SolutionsArchitectSpecialist",
    "SpecialistDispatchResult",
    "SpecialistResponse",
    "UnknownRouteError",
    "build_router_mock_rules",
    "build_sample_deal_desk_requests",
]
