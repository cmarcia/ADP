"""Active ResamplingRetriever executing retrieve -> evaluate -> reformulate loops."""

from adp_patterns.core.element import Element
from adp_patterns.patterns.retriever.models import RetrievalQuery, RetrievalResult
from adp_patterns.patterns.retriever.query_reformulator_element import (
    QueryReformulatorElement,
)
from adp_patterns.patterns.retriever.retrieval_relevance_evaluator import (
    RetrievalRelevanceEvaluator,
)


class ResamplingRetriever(Element[RetrievalQuery, RetrievalResult]):
    """Active retriever that evaluates evidence relevance and reformulates up to n_max_trials."""

    def __init__(
        self,
        base_retriever: Element[RetrievalQuery, RetrievalResult],
        relevance_evaluator: RetrievalRelevanceEvaluator,
        query_reformulator: QueryReformulatorElement,
        *,
        n_max_trials: int = 3,
        name: str = "resampling_retriever",
    ) -> None:
        super().__init__(name=name)
        if n_max_trials < 1:
            raise ValueError("ResamplingRetriever requires n_max_trials >= 1.")
        self._base_retriever = base_retriever
        self._relevance_evaluator = relevance_evaluator
        self._query_reformulator = query_reformulator
        self._n_max_trials = n_max_trials

    async def run(self, input_data: RetrievalQuery) -> RetrievalResult:
        """Iteratively retrieve, evaluate relevance, and reformulate until passing or exhausted."""
        current_query = input_data
        queries_tried: list[str] = []
        best_result: RetrievalResult | None = None
        best_confidence = -1.0

        for trial in range(1, self._n_max_trials + 1):
            queries_tried.append(current_query.query_text)
            trial_result = await self._base_retriever.run(current_query)
            assessment = await self._relevance_evaluator.run(
                (input_data.query_text, trial_result.documents)
            )

            if assessment.confidence >= best_confidence:
                best_confidence = assessment.confidence
                best_result = trial_result

            if assessment.is_relevant:
                return RetrievalResult(
                    original_query=input_data.query_text,
                    effective_query=current_query.query_text,
                    strategy="resampling",
                    documents=trial_result.documents,
                    candidate_count=trial_result.candidate_count,
                    reranked=trial_result.reranked,
                    trials_used=trial,
                    queries_tried=tuple(queries_tried),
                    relevance_passed=True,
                )

            if trial < self._n_max_trials:
                reformulation = await self._query_reformulator.run(
                    (input_data.query_text, assessment, tuple(queries_tried))
                )
                current_query = input_data.model_copy(
                    update={"query_text": reformulation.reformulated_query}
                )

        assert best_result is not None
        return RetrievalResult(
            original_query=input_data.query_text,
            effective_query=best_result.effective_query,
            strategy="resampling",
            documents=best_result.documents,
            candidate_count=best_result.candidate_count,
            reranked=best_result.reranked,
            trials_used=self._n_max_trials,
            queries_tried=tuple(queries_tried),
            relevance_passed=False,
        )
