"""Immutable confirmation receipt returned by CatalogPublishTool."""

from pydantic import BaseModel, ConfigDict, Field


class CatalogPublishReceipt(BaseModel):
    """Confirmation envelope returned when a listing is published to the marketplace catalog."""

    model_config = ConfigDict(frozen=True)

    listing_id: str
    sku: str
    status: str = "published"
    published_price_usd: float = Field(gt=0.0)
