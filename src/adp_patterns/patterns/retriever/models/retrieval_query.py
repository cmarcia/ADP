"""Immutable retrieval query contract for all Retriever pattern variants."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.document_category import DocumentCategory


class RetrievalQuery(BaseModel):
    """Structured query passed into Retriever, HybridRetriever, and ResamplingRetriever."""

    model_config = ConfigDict(frozen=True)

    query_text: str = Field(min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)
    fetch_k: int = Field(default=8, ge=1, le=50)
    category_filter: DocumentCategory | None = None
    metadata_filters: dict[str, str] = Field(default_factory=dict)
