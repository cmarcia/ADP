"""Reconciler element synthesizing parallel Top-K specialist outputs into one response."""

from collections.abc import Sequence

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.router.models.reconciled_rfp_response import (
    ReconciledRFPResponse,
)
from adp_patterns.patterns.router.models.specialist_dispatch_result import (
    SpecialistDispatchResult,
)
from adp_patterns.patterns.router.models.specialist_response import SpecialistResponse


class EnsembleRFPReconciler(
    IntelligentElement[
        Sequence[SpecialistDispatchResult[SpecialistResponse]],
        ReconciledRFPResponse,
    ]
):
    """Synthesizes parallel specialist findings into a unified ReconciledRFPResponse."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "ensemble_rfp_reconciler",
        task_tag: str = "router_ensemble_reconciler",
        temperature: float = 0.0,
    ) -> None:
        system_instruction = (
            "You are the Enterprise Deal Desk Executive Reconciler. "
            "Merge the parallel specialist responses into a single cohesive "
            "ReconciledRFPResponse, resolving any commercial-vs-legal or "
            "technical dependencies and flagging whether joint executive signoff "
            "is required."
        )
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=system_instruction,
            prompt_builder=self._build_prompt,
            response_schema=ReconciledRFPResponse,
            task_tag=task_tag,
            temperature=temperature,
        )

    @staticmethod
    def _build_prompt(
        results: Sequence[SpecialistDispatchResult[SpecialistResponse]],
    ) -> str:
        sections: list[str] = []
        for item in results:
            resp = item.output
            actions = "; ".join(resp.action_items) if resp.action_items else "None"
            risks = "; ".join(resp.risk_flags) if resp.risk_flags else "None"
            sections.append(
                f"Rank #{item.rank} Specialist ({item.route_key} / {resp.domain.value}):\n"
                f"  Request ID: {resp.request_id}\n"
                f"  Summary: {resp.summary}\n"
                f"  Action Items: {actions}\n"
                f"  Approval Required: {resp.approval_required}\n"
                f"  Risk Flags: {risks}"
            )
        return (
            "Reconcile the following parallel Deal Desk specialist responses:\n\n"
            + "\n\n".join(sections)
        )
