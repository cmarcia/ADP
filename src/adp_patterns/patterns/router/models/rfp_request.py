"""Inbound enterprise RFP and procurement request contract."""

from pydantic import BaseModel, ConfigDict, Field


class RFPRequest(BaseModel):
    """Immutable inbound procurement or RFP request submitted to the Deal Desk."""

    model_config = ConfigDict(frozen=True)

    request_id: str
    account_name: str
    deal_value_usd: int = Field(ge=0)
    requester_role: str
    subject: str
    body: str
    attachments: tuple[str, ...] = ()
    urgency: str = "standard"
