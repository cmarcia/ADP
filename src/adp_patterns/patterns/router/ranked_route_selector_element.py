"""LLM-backed ranked candidate selector for Top-K EnsembleRouter dispatch."""

from collections.abc import Mapping

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.ranked_route_decision import RankedRouteDecision
from adp_patterns.patterns.router.models.rfp_request import RFPRequest


class RankedRouteSelectorElement(IntelligentElement[RFPRequest, RankedRouteDecision]):
    """Ranks candidate specialist domains for cross-functional RFP requests."""

    def __init__(
        self,
        llm_client: LLMClient,
        allowed_routes: Mapping[str, str],
        *,
        name: str = "ranked_route_selector",
        task_tag: str = "router_ensemble_ranker",
        temperature: float = 0.0,
    ) -> None:
        if not allowed_routes:
            raise ValueError(
                "RankedRouteSelectorElement requires at least one allowed route."
            )
        self.allowed_routes: dict[str, str] = dict(allowed_routes)
        catalog_lines = "\n".join(
            f"- {key}: {description}" for key, description in self.allowed_routes.items()
        )
        system_instruction = (
            "You are an Enterprise SaaS Deal Desk multi-domain triage ranker. "
            "For complex or cross-functional RFP requests, rank the most relevant "
            "specialist route keys in descending order of relevance from:\n"
            f"{catalog_lines}\n"
            "Return a structured RankedRouteDecision with ranked_keys, "
            "confidence_scores per key, and a concise rationale."
        )
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=system_instruction,
            prompt_builder=self._build_prompt,
            response_schema=RankedRouteDecision,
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
