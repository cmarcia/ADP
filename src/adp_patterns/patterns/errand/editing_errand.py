"""Editing Errand variant for single-purpose decorator-style text rewrites."""

from adp_patterns.core import Element, LLMClient, LLMRequest


class EditingErrand(Element[str, str]):
    """Applies one focused editorial transformation to an input text string."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        editing_instruction: str,
        *,
        task_tag: str = "editing_pass",
        temperature: float = 0.2,
        max_output_tokens: int | None = 512,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._editing_instruction = editing_instruction
        self._task_tag = task_tag
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens

    async def run(self, input_data: str) -> str:
        """Transform input_data according to editing_instruction and return trimmed text."""
        request = LLMRequest(
            prompt=input_data,
            system_instruction=self._editing_instruction,
            task_tag=self._task_tag,
            temperature=self._temperature,
            max_output_tokens=self._max_output_tokens,
        )
        response = await self._llm_client.generate(request)
        return response.text.strip()
