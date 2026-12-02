"""Grounded synthesis element emitting a citation-backed CustomsAdvisory."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.retriever.models import (
    CustomsAdvisory,
    RetrievalResult,
    ShipmentAdvisoryRequest,
)

_ADVISORY_SYSTEM_INSTRUCTION = (
    "You are a senior global customs broker and maritime trade compliance advisor. "
    "Synthesize a structured CustomsAdvisory grounded EXCLUSIVELY in the retrieved "
    "documents provided in the prompt. Every cited_doc_ids entry MUST exactly match "
    "a [doc_id] from the Retrieved Evidence block. Never invent tariff codes or port rules "
    "not supported by the retrieved evidence."
)


def _build_advisory_prompt(
    input_data: tuple[ShipmentAdvisoryRequest, RetrievalResult],
) -> str:
    request, retrieval = input_data
    lines = [
        f"Shipment ID: {request.shipment_id}",
        f"Route: {request.origin_port} -> {request.destination_port}",
        f"Cargo: {request.cargo_description}",
        f"Incoterms: {request.incoterms}",
        f"Operator Query: {request.query}",
        f"Effective Retrieval Query: {retrieval.effective_query}",
        "",
        "Retrieved Evidence:",
    ]
    for item in retrieval.documents:
        doc = item.document
        lines.append(
            f"- [{doc.doc_id}] ({doc.category.value}, score={item.score:.4f}) "
            f"{doc.title}: {doc.content}"
        )
    lines.append(
        "\nReturn a CustomsAdvisory JSON citing only the retrieved doc_id values above."
    )
    return "\n".join(lines)


class CustomsAdvisoryElement(
    IntelligentElement[tuple[ShipmentAdvisoryRequest, RetrievalResult], CustomsAdvisory]
):
    """Generates a grounded CustomsAdvisory citing explicit retrieved document IDs."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "customs_advisory_element",
        task_tag: str = "retriever_customs_advisory",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_ADVISORY_SYSTEM_INSTRUCTION,
            prompt_builder=_build_advisory_prompt,
            response_schema=CustomsAdvisory,
            task_tag=task_tag,
            temperature=temperature,
        )
