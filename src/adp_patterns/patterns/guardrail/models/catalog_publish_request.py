"""Structured tool payload sent across the external marketplace catalog API boundary."""

from pydantic import BaseModel, ConfigDict, Field


class CatalogPublishRequest(BaseModel):
    """Validated publication payload consumed by CatalogPublishTool."""

    model_config = ConfigDict(frozen=True)

    sku: str
    seller_id: str
    category: str
    headline: str
    marketing_description: str
    bullet_points: tuple[str, ...] = ()
    price_usd: float = Field(gt=0.0)
    category_min_price_usd: float = Field(gt=0.0)
