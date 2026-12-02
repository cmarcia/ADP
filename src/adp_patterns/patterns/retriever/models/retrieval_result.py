"""Immutable result envelope returned by all Retriever pattern variants."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.retrieved_document import RetrievedDocument


class RetrievalResult(BaseModel):
    """Structured output of a dense, hybrid, or active resampling retrieval pipeline."""

    model_config = ConfigDict(frozen=True)

    original_query: str = Field(min_length=1)
    effective_query: str = Field(min_length=1)
    strategy: str = Field(min_length=1)
    documents: tuple[RetrievedDocument, ...] = Field(default_factory=tuple)
    candidate_count: int = Field(default=0, ge=0)
    reranked: bool = False
    trials_used: int = Field(default=1, ge=1)
    queries_tried: tuple[str, ...] = Field(default_factory=tuple)
    relevance_passed: bool | None = None
