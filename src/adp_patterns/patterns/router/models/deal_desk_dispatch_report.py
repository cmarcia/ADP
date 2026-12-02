"""End-to-end report aggregating all four Router topologies in DealDeskDispatcher."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.router.models.ensemble_route_result import EnsembleRouteResult
from adp_patterns.patterns.router.models.proximity_route_result import ProximityRouteResult
from adp_patterns.patterns.router.models.reconciled_rfp_response import ReconciledRFPResponse
from adp_patterns.patterns.router.models.routed_response import RoutedResponse
from adp_patterns.patterns.router.models.specialist_response import SpecialistResponse


class DealDeskDispatchReport(BaseModel):
    """Consolidated report across direct, hierarchical, ensemble, and proximity routing."""

    model_config = ConfigDict(frozen=True)

    direct_dispatch: RoutedResponse[SpecialistResponse]
    hierarchical_dispatch: RoutedResponse[SpecialistResponse]
    ensemble_dispatch: EnsembleRouteResult[SpecialistResponse, ReconciledRFPResponse]
    proximity_dispatch: ProximityRouteResult[SpecialistResponse]
