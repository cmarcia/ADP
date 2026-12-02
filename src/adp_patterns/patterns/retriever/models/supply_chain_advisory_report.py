"""Immutable end-to-end report emitted by SupplyChainAdvisoryEngine."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.retriever.models.customs_advisory import CustomsAdvisory
from adp_patterns.patterns.retriever.models.retrieval_result import RetrievalResult


class SupplyChainAdvisoryReport(BaseModel):
    """Complete retrieval comparison and grounded advisory report for a shipment."""

    model_config = ConfigDict(frozen=True)

    shipment_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    vector_backend: str = Field(min_length=1)
    dense_retrieval: RetrievalResult
    hybrid_retrieval: RetrievalResult
    resampling_retrieval: RetrievalResult
    advisory: CustomsAdvisory
