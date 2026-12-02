"""Immutable scored document returned by a retrieval stage."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.knowledge_document import KnowledgeDocument


class RetrievedDocument(BaseModel):
    """A KnowledgeDocument paired with its retrieval score, rank, and source stage."""

    model_config = ConfigDict(frozen=True)

    document: KnowledgeDocument
    score: float
    source: str = Field(min_length=1)
    rank: int = Field(ge=1)
    rerank_reason: str | None = None
