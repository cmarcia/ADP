"""IntelligentElement that reformulates underspecified queries after low relevance."""

from collections.abc import Sequence

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.retriever.models import QueryReformulation, RelevanceAssessment

_REFORMULATOR_SYSTEM_INSTRUCTION = (
    "You are a search query reformulator for global logistics, customs tariff schedules, "
    "and port terminal bulletins. Given an original operator query, previously tried queries, "
    "and missing evidence aspects, produce a sharper, domain-specific reformulated_query "
    "incorporating canonical port UN/LOCODEs (e.g., USLAX, USLGB, NLRTM), HS codes, "
    "UN hazmat numbers, or regulatory terms (e.g., FMC OSRA demurrage, detention free time)."
)


def _build_reformulation_prompt(
    input_data: tuple[str, RelevanceAssessment, Sequence[str]],
) -> str:
    original_query, assessment, previous_queries = input_data
    tried = "\n".join(f"  - {q}" for q in previous_queries)
    missing = ", ".join(assessment.missing_aspects) or "specific regulatory evidence"
    return (
        f"Original Query: {original_query}\n"
        f"Previously Tried Queries:\n{tried}\n"
        f"Evaluator Reasoning: {assessment.reasoning}\n"
        f"Missing Aspects: {missing}\n\n"
        "Return a QueryReformulation JSON with a more targeted reformulated_query."
    )


class QueryReformulatorElement(
    IntelligentElement[
        tuple[str, RelevanceAssessment, Sequence[str]],
        QueryReformulation,
    ]
):
    """Generates targeted alternative queries when initial retrieval lacks relevance."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "query_reformulator",
        task_tag: str = "retriever_query_reformulate",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_REFORMULATOR_SYSTEM_INSTRUCTION,
            prompt_builder=_build_reformulation_prompt,
            response_schema=QueryReformulation,
            task_tag=task_tag,
            temperature=temperature,
        )
