"""Structured Extraction Errand variant backed by Pydantic v2 schemas."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from adp_patterns.core import Element, LLMClient, LLMRequest


class StructuredExtractionErrand[SchemaT: BaseModel](Element[Any, SchemaT]):
    """Extracts unstructured text into a validated Pydantic v2 schema."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        response_schema: type[SchemaT],
        extraction_instruction: str,
        *,
        input_formatter: Callable[[Any], str] = str,
        task_tag: str = "structured_extraction",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._response_schema = response_schema
        self._extraction_instruction = extraction_instruction
        self._input_formatter = input_formatter
        self._task_tag = task_tag
        self._temperature = temperature

    async def run(self, input_data: Any) -> SchemaT:
        """Invoke generate_structured and return the validated schema instance."""
        formatted_text = self._input_formatter(input_data)
        request = LLMRequest(
            prompt=formatted_text,
            system_instruction=self._extraction_instruction,
            task_tag=self._task_tag,
            temperature=self._temperature,
        )
        parsed, _ = await self._llm_client.generate_structured(
            request,
            self._response_schema,
        )
        return parsed
