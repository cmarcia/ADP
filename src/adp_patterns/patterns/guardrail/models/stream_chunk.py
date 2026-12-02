"""Incremental output chunk emitted by StreamingGuardrail."""

from pydantic import BaseModel, ConfigDict, Field


class StreamChunk(BaseModel):
    """Single streamed token chunk or terminal retraction event for closed-ecosystem UIs."""

    model_config = ConfigDict(frozen=True)

    index: int = Field(ge=0)
    text: str
    retracted: bool = False
    replacement_message: str | None = None
