"""RunbookAnalyzerElement extracting actionable guidance from a single retrieved SRE runbook."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.models import RunbookActionExtract
from adp_patterns.patterns.retriever.models import RetrievedDocument

_SYSTEM_INSTRUCTION = (
    "You are a Staff SRE extracting structured operational procedures from a single historical "
    "SRE runbook or postmortem precedent. Identify matching symptoms, immediate mitigations, "
    "long-term preventive actions, and concrete rollback triggers."
)


def _build_runbook_prompt(retrieved: RetrievedDocument) -> str:
    doc = retrieved.document
    return (
        "Extract actionable remediation guidance from this retrieved SRE runbook "
        "and return a structured RunbookActionExtract.\n"
        f"Document ID: {doc.doc_id}\n"
        f"Title: {doc.title}\n"
        f"Retrieval Rank: {retrieved.rank} (score={retrieved.score:.4f})\n\n"
        f"{doc.content}"
    )


class RunbookAnalyzerElement(IntelligentElement[RetrievedDocument, RunbookActionExtract]):
    """Stage 2 processor for RetrieverProcessRecompose operating on one retrieved runbook."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "runbook_analyzer",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_SYSTEM_INSTRUCTION,
            prompt_builder=_build_runbook_prompt,
            response_schema=RunbookActionExtract,
            task_tag="dpr_runbook_analysis",
            temperature=temperature,
        )
