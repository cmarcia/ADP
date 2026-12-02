"""Stateless LLM-backed Element primitive."""

from collections.abc import Callable
from typing import cast

from pydantic import BaseModel

from adp_patterns.core.element import Element
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.core.models import LLMRequest


class IntelligentElement[InputT, OutputT](Element[InputT, OutputT]):
    """Stateless Element that invokes an LLMClient with a focused prompt."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        system_instruction: str,
        prompt_builder: Callable[[InputT], str],
        *,
        response_schema: type[BaseModel] | None = None,
        output_parser: Callable[[str], OutputT] | None = None,
        task_tag: str = "default",
        temperature: float = 0.0,
        max_output_tokens: int | None = None,
    ) -> None:
        super().__init__(name=name)
        self.llm_client = llm_client
        self.system_instruction = system_instruction
        self._prompt_builder = prompt_builder
        self._response_schema = response_schema
        self._output_parser = output_parser
        self.task_tag = task_tag
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens

    async def run(self, input_data: InputT) -> OutputT:
        """Build a focused request, invoke the LLMClient, and return typed output."""
        prompt = self._prompt_builder(input_data)
        request = LLMRequest(
            prompt=prompt,
            system_instruction=self.system_instruction,
            task_tag=self.task_tag,
            temperature=self.temperature,
            max_output_tokens=self.max_output_tokens,
        )

        if self._response_schema is not None:
            parsed, _ = await self.llm_client.generate_structured(
                request,
                self._response_schema,
            )
            return cast(OutputT, parsed)

        response = await self.llm_client.generate(request)
        if self._output_parser is not None:
            return self._output_parser(response.text)
        return cast(OutputT, response.text)
