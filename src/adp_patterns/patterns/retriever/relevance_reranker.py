"""Stage 3 cross-scoring reranker narrowing high-recall candidates to top_k."""

from collections.abc import Sequence

from adp_patterns.core.element import Element
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.core.models import LLMRequest
from adp_patterns.patterns.retriever.models import RerankBatchOutput, RetrievedDocument

_RERANK_SYSTEM_INSTRUCTION = (
    "You are a precision search reranker for a global logistics and customs compliance "
    "knowledge base. Given a query and candidate documents, assign each candidate a "
    "relevance_score in [0.0, 1.0] and a concise rationale. Prioritize exact HS codes, "
    "UN hazmat identifiers, port UN/LOCODE matches, and direct regulatory answers."
)


class RelevanceReranker(
    Element[tuple[str, Sequence[RetrievedDocument], int], list[RetrievedDocument]]
):
    """LLM-backed cross-scoring reranker refining fetch_k candidates down to top_k."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "relevance_reranker",
        task_tag: str = "retriever_rerank",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._task_tag = task_tag
        self._temperature = temperature

    @staticmethod
    def _build_prompt(
        query_text: str,
        candidates: Sequence[RetrievedDocument],
    ) -> str:
        lines = [f"Query: {query_text}", "", "Candidate Documents:"]
        for idx, candidate in enumerate(candidates, start=1):
            doc = candidate.document
            lines.append(
                f"{idx}. [{doc.doc_id}] ({doc.category.value}) {doc.title}: {doc.content}"
            )
        lines.append(
            "\nReturn a RerankBatchOutput JSON scoring every candidate doc_id by relevance."
        )
        return "\n".join(lines)

    async def rerank(
        self,
        query_text: str,
        candidates: Sequence[RetrievedDocument],
        *,
        top_k: int,
    ) -> list[RetrievedDocument]:
        """Cross-score candidate documents against the query and return the top_k."""
        if not candidates or top_k < 1:
            return []

        request = LLMRequest(
            prompt=self._build_prompt(query_text, candidates),
            system_instruction=_RERANK_SYSTEM_INSTRUCTION,
            task_tag=self._task_tag,
            temperature=self._temperature,
        )
        batch, _ = await self._llm_client.generate_structured(request, RerankBatchOutput)
        judgments_by_id = {j.doc_id: j for j in batch.judgments}

        scored: list[tuple[float, str, RetrievedDocument, str | None]] = []
        for candidate in candidates:
            doc_id = candidate.document.doc_id
            judgment = judgments_by_id.get(doc_id)
            if judgment is not None:
                scored.append(
                    (judgment.relevance_score, doc_id, candidate, judgment.rationale)
                )
            else:
                scored.append((candidate.score * 0.1, doc_id, candidate, None))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            RetrievedDocument(
                document=candidate.document,
                score=score,
                source="reranked",
                rank=rank,
                rerank_reason=rationale,
            )
            for rank, (score, _, candidate, rationale) in enumerate(
                scored[:top_k], start=1
            )
        ]

    async def run(
        self,
        input_data: tuple[str, Sequence[RetrievedDocument], int],
    ) -> list[RetrievedDocument]:
        """Element entrypoint delegating to rerank(query_text, candidates, top_k)."""
        query_text, candidates, top_k = input_data
        return await self.rerank(query_text, candidates, top_k=top_k)
