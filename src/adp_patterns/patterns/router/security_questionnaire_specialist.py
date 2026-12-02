"""InfoSec & Compliance Questionnaire specialist element for Enterprise SaaS Deal Desk."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.rfp_request import RFPRequest
from adp_patterns.patterns.router.models.specialist_response import SpecialistResponse


class SecurityQuestionnaireSpecialist(IntelligentElement[RFPRequest, SpecialistResponse]):
    """Handles SOC 2 Type II, ISO 27001, data residency, and KMS encryption attestations."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "security_questionnaire_specialist",
        task_tag: str = "router_specialist_security",
        temperature: float = 0.0,
    ) -> None:
        system_instruction = (
            "You are the Enterprise InfoSec & Compliance Questionnaire Specialist. "
            "Focus strictly on SOC 2 Type II, ISO 27001, regional data residency, "
            "KMS customer-managed encryption keys, and penetration test evidence. "
            "Never quote commercial pricing or alter MSA liability terms. "
            "Return a SpecialistResponse with domain='security_questionnaire'."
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
            f"Respond to InfoSec compliance request {request.request_id} for "
            f"{request.account_name} (ARR: ${request.deal_value_usd:,}).\n"
            f"Requester: {request.requester_role}\n"
            f"Subject: {request.subject}\n"
            f"Details:\n{request.body}"
        )
