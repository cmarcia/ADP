"""IntelligentElement evaluating whether retrieved evidence answers the query."""

from collections.abc import Sequence

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.retriever.models import RelevanceAssessment, RetrievedDocument

_EVALUATOR_SYSTEM_INSTRUCTION = (
    "You are a strict retrieval relevance evaluator for global logistics and trade compliance. "
    "Inspect the original user query and the retrieved documents. Set is_relevant=true ONLY "
    "if the retrieved documents directly address the specific regulatory codes, port tariff "
    "rules, or operational obligations asked about. Otherwise set is_relevant=false and list "
    "concrete missing_aspects so a query reformulator can target the missing evidence."
)


def _build_relevance_prompt(
    input_data: tuple[str, Sequence[RetrievedDocument]],
) -> str:
    query_text, documents = input_data
    lines = [f"Original Query: {query_text}", "", "Retrieved Evidence:"]
    if not documents:
        lines.append("(No documents retrieved)")
    else:
        for item in documents:
            doc = item.document
            lines.append(
                f"- Rank {item.rank} [{doc.doc_id}] (score={item.score:.4f}, "
                f"category={doc.category.value}) {doc.title}: {doc.content}"
            )
    lines.append("\nReturn a RelevanceAssessment JSON.")
    return "\n".join(lines)


class RetrievalRelevanceEvaluator(
    IntelligentElement[tuple[str, Sequence[RetrievedDocument]], RelevanceAssessment]
):
    """Evaluates whether retrieved documents contain sufficient grounded evidence."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "retrieval_relevance_evaluator",
        task_tag: str = "retriever_relevance_eval",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_EVALUATOR_SYSTEM_INSTRUCTION,
            prompt_builder=_build_relevance_prompt,
            response_schema=RelevanceAssessment,
            task_tag=task_tag,
            temperature=temperature,
        )
