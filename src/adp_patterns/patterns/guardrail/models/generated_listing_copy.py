"""AI-generated promotional listing copy produced by ListingCopyGenerator."""

from pydantic import BaseModel, ConfigDict


class GeneratedListingCopy(BaseModel):
    """Structured marketing copy produced for a seller listing submission."""

    model_config = ConfigDict(frozen=True)

    sku: str
    headline: str
    marketing_description: str
    bullet_points: tuple[str, ...] = ()
