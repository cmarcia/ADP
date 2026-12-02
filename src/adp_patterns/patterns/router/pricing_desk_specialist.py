"""Commercial Pricing Desk specialist element for Enterprise SaaS Deal Desk."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.rfp_request import RFPRequest
from adp_patterns.patterns.router.models.specialist_response import SpecialistResponse


class PricingDeskSpecialist(IntelligentElement[RFPRequest, SpecialistResponse]):
    """Evaluates multi-year ramps, volume discounts, renewal caps, and ARR margin floors."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "pricing_desk_specialist",
        task_tag: str = "router_specialist_pricing",
        temperature: float = 0.0,
    ) -> None:
        system_instruction = (
            "You are the Enterprise SaaS Commercial Pricing Desk Specialist. "
            "Focus strictly on multi-year seat ramps, volume discount guardrails, "
            "renewal price caps, and ARR margin floors. Never provide legal advice "
            "or security compliance attestations. Return a SpecialistResponse with "
            "domain='pricing_desk'."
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
            f"Evaluate commercial pricing request {request.request_id} for "
            f"{request.account_name} (ARR: ${request.deal_value_usd:,}).\n"
            f"Requester: {request.requester_role}\n"
            f"Subject: {request.subject}\n"
            f"Details:\n{request.body}"
        )
