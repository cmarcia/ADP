"""Simulated external marketplace catalog API tool recording published requests."""

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail.models import CatalogPublishReceipt, CatalogPublishRequest


class CatalogPublishTool(Element[CatalogPublishRequest, CatalogPublishReceipt]):
    """Side-effecting external tool adapter simulating live marketplace catalog publication."""

    def __init__(self, name: str = "catalog_publish_tool") -> None:
        super().__init__(name=name)
        self.published_requests: list[CatalogPublishRequest] = []

    async def run(self, input_data: CatalogPublishRequest) -> CatalogPublishReceipt:
        """Record the published catalog request and return a live publication receipt."""
        self.published_requests.append(input_data)
        listing_id = f"LST-{len(self.published_requests):04d}-{input_data.sku}"
        return CatalogPublishReceipt(
            listing_id=listing_id,
            sku=input_data.sku,
            status="published",
            published_price_usd=input_data.price_usd,
        )
