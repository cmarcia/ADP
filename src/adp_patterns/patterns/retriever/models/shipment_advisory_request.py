"""Immutable shipment advisory request for SupplyChainAdvisoryEngine."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.document_category import DocumentCategory


class ShipmentAdvisoryRequest(BaseModel):
    """Operator shipment inquiry entering the SupplyChainAdvisoryEngine."""

    model_config = ConfigDict(frozen=True)

    shipment_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    origin_port: str = Field(min_length=1)
    destination_port: str = Field(min_length=1)
    cargo_description: str = Field(min_length=1)
    incoterms: str = Field(default="CIF", min_length=3)
    category_filter: DocumentCategory | None = None
    top_k: int = Field(default=3, ge=1, le=10)
