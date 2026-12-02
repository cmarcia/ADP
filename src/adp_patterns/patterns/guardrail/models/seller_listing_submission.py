"""Raw third-party seller product listing submission entering the compliance pipeline."""

from pydantic import BaseModel, ConfigDict, Field


class SellerListingSubmission(BaseModel):
    """Seller-submitted product details prior to copy enrichment and catalog publication."""

    model_config = ConfigDict(frozen=True)

    sku: str
    seller_id: str
    category: str
    title: str
    raw_description: str
    price_usd: float = Field(gt=0.0)
    category_min_price_usd: float = Field(gt=0.0)
    promotional_claims: tuple[str, ...] = ()
