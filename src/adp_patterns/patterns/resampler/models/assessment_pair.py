"""Immutable input/output pair evaluated by a Resampler criterion assessor."""

from pydantic import BaseModel, ConfigDict


class AssessmentPair[InputT, OutputT](BaseModel):
    """Pairs the original task input with a candidate worker output for assessment."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    input_data: InputT
    output_data: OutputT
