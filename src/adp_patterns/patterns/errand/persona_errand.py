"""Persona Errand variant that isolates reasoning traces and returns PersonaReview."""

import re
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import ValidationError

from adp_patterns.core import Element, LLMClient, LLMRequest, StructuredOutputError
from adp_patterns.patterns.errand.models import PersonaReview

_RESULT_TAG_PATTERN = re.compile(r"<result>\s*(.*?)\s*</result>", re.DOTALL)


class PersonaErrand(Element[Any, PersonaReview]):
    """Evaluates input from a specialized persona, discarding intermediate reasoning.

    The model is instructed to place any chain-of-thought analysis outside
    <result>...</result> tags and emit the final PersonaReview JSON inside the tags.
    Only the parsed PersonaReview crosses the errand boundary.
    """

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        persona_name: str,
        persona_description: str,
        evaluation_criteria: Sequence[str],
        *,
        input_formatter: Callable[[Any], str] = str,
        task_tag: str = "persona_review",
        temperature: float = 0.1,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self.persona_name = persona_name
        self._persona_description = persona_description
        self._evaluation_criteria: tuple[str, ...] = tuple(evaluation_criteria)
        self._input_formatter = input_formatter
        self._task_tag = task_tag
        self._temperature = temperature

    def _build_system_instruction(self) -> str:
        criteria_lines = "\n".join(f"- {criterion}" for criterion in self._evaluation_criteria)
        return (
            f"You are acting strictly as: {self.persona_name}.\n"
            f"Role description: {self._persona_description}\n"
            f"Evaluation criteria:\n{criteria_lines}\n\n"
            "You may write brief analysis outside the result tags, then output ONLY a valid "
            "JSON object matching the PersonaReview schema inside <result>...</result> tags."
        )

    @staticmethod
    def _extract_result_payload(raw_text: str) -> str:
        match = _RESULT_TAG_PATTERN.search(raw_text)
        if match is None:
            raise StructuredOutputError(
                "PersonaErrand response is missing required <result>...</result> tags."
            )
        return match.group(1).strip()

    async def run(self, input_data: Any) -> PersonaReview:
        """Run the persona review, discard reasoning traces, and return PersonaReview."""
        formatted_input = self._input_formatter(input_data)
        request = LLMRequest(
            prompt=formatted_input,
            system_instruction=self._build_system_instruction(),
            task_tag=self._task_tag,
            temperature=self._temperature,
        )
        response = await self._llm_client.generate(request)
        payload = self._extract_result_payload(response.text)

        try:
            return PersonaReview.model_validate_json(payload)
        except ValidationError as exc:
            raise StructuredOutputError(
                f"PersonaErrand <result> payload failed PersonaReview validation: {exc}"
            ) from exc
