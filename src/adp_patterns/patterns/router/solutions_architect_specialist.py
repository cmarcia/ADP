"""Solutions Architect specialist element for Enterprise SaaS Deal Desk."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.rfp_request import RFPRequest
from adp_patterns.patterns.router.models.specialist_response import SpecialistResponse


class SolutionsArchitectSpecialist(IntelligentElement[RFPRequest, SpecialistResponse]):
    """Handles SSO/SAML, VPC peering, API throughput SLAs, and integration blueprints."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "solutions_architect_specialist",
        task_tag: str = "router_specialist_sa",
        temperature: float = 0.0,
    ) -> None:
        system_instruction = (
            "You are the Enterprise Solutions Architect Specialist. "
            "Focus strictly on SSO/SAML federation, AWS/GCP VPC peering, API "
            "throughput architecture, and technical deployment blueprints. "
            "Never commit to legal liability terms or commercial discounts. "
            "Return a SpecialistResponse with domain='solutions_architect'."
        )
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=system_instruction,
            prompt_builder=self._build_prompt,
            response_schema=SpecialistResponse,
            task_tag=task_tag,
            temperature=temperature,
        )

    @staticmethod
    def _build_prompt(request: RFPRequest) -> str:
        return (
            f"Design technical architecture response for {request.request_id} "
            f"({request.account_name}, ARR: ${request.deal_value_usd:,}).\n"
            f"Requester: {request.requester_role}\n"
            f"Subject: {request.subject}\n"
            f"Details:\n{request.body}"
        )
