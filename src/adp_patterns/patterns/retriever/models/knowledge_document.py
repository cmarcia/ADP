"""Immutable knowledge base document model for retrieval indexing."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.document_category import DocumentCategory


class KnowledgeDocument(BaseModel):
    """A single curated document stored in dense and sparse retrieval indexes."""

    model_config = ConfigDict(frozen=True)

    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    category: DocumentCategory
    metadata: dict[str, str] = Field(default_factory=dict)

    def to_index_text(self) -> str:
        """Render title, category, metadata, and content into a single indexable string."""
        meta_parts = [f"{key}={value}" for key, value in sorted(self.metadata.items())]
        meta_block = f" [{' '.join(meta_parts)}]" if meta_parts else ""
        return f"{self.title} ({self.category.value}){meta_block}: {self.content}"
