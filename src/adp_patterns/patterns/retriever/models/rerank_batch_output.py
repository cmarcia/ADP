"""Immutable batch output produced by RelevanceReranker."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.rerank_judgment import RerankJudgment


class RerankBatchOutput(BaseModel):
    """Structured LLM response containing scored rerank judgments for candidate documents."""

    model_config = ConfigDict(frozen=True)

    judgments: tuple[RerankJudgment, ...] = Field(default_factory=tuple)
