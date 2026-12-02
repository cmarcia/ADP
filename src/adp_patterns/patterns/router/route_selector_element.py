"""Reusable LLM-backed single-target selector for Deal Desk RFP routing."""

from collections.abc import Mapping

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.rfp_request import RFPRequest
from adp_patterns.patterns.router.models.route_decision import RouteDecision


class RouteSelectorElement(IntelligentElement[RFPRequest, RouteDecision]):
    """Classifies an inbound RFPRequest into one route key from allowed_routes."""

    def __init__(
        self,
        llm_client: LLMClient,
        allowed_routes: Mapping[str, str],
        *,
        name: str = "route_selector",
        task_tag: str = "router_selector",
        temperature: float = 0.0,
    ) -> None:
        if not allowed_routes:
            raise ValueError("RouteSelectorElement requires at least one allowed route.")
        self.allowed_routes: dict[str, str] = dict(allowed_routes)
        catalog_lines = "\n".join(
            f"- {key}: {description}" for key, description in self.allowed_routes.items()
        )
        system_instruction = (
            "You are a precision Enterprise SaaS Deal Desk routing classifier. "
            "Inspect the inbound RFP/procurement request and choose the single best "
            "target_key strictly from the allowed routes below:\n"
            f"{catalog_lines}\n"
            "Return a structured RouteDecision with target_key, confidence (0.0-1.0), "
            "and a concise rationale."
        )
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=system_instruction,
            prompt_builder=self._build_prompt,
            response_schema=RouteDecision,
            task_tag=task_tag,
            temperature=temperature,
        )

    @staticmethod
    def _build_prompt(request: RFPRequest) -> str:
        attachments = ", ".join(request.attachments) if request.attachments else "None"
        return (
            f"Request ID: {request.request_id}\n"
            f"Account: {request.account_name} (ARR: ${request.deal_value_usd:,})\n"
            f"Requester Role: {request.requester_role}\n"
            f"Urgency: {request.urgency}\n"
            f"Subject: {request.subject}\n"
            f"Attachments: {attachments}\n"
            f"Body:\n{request.body}"
        )
