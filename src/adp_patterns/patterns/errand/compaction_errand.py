"""Compaction Errand variant that distills noisy threads into CompactionDigest."""

from collections.abc import Callable, Sequence
from typing import Any

from adp_patterns.core import Element, LLMClient, LLMRequest
from adp_patterns.patterns.errand.models import CompactionDigest


class CompactionErrand(Element[Any, CompactionDigest]):
    """Compresses multi-message review or discussion threads into a dense digest."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        *,
        focus_instruction: str = (
            "Distill the review discussion thread into key engineering decisions, "
            "open questions, concrete action items, and a concise summary. "
            "Discard banter, formatting nitpicks, and off-topic remarks."
        ),
        input_formatter: Callable[[Any], Sequence[str]] | None = None,
        task_tag: str = "compaction_digest",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._focus_instruction = focus_instruction
        self._input_formatter = input_formatter
        self._task_tag = task_tag
        self._temperature = temperature

    async def run(self, input_data: Any) -> CompactionDigest:
        """Compact a sequence of messages into a structured CompactionDigest."""
        messages: Sequence[str] = (
            self._input_formatter(input_data)
            if self._input_formatter is not None
            else input_data
        )
        if not messages:
            return CompactionDigest(
                decisions=(),
                open_questions=(),
                action_items=(),
                summary="No review comments were recorded on this pull request.",
            )

        numbered_thread = "\n".join(
            f"[{idx}] {comment}" for idx, comment in enumerate(messages, start=1)
        )
        request = LLMRequest(
            prompt=f"Review thread ({len(messages)} comments):\n{numbered_thread}",
            system_instruction=self._focus_instruction,
            task_tag=self._task_tag,
            temperature=self._temperature,
        )
        digest, _ = await self._llm_client.generate_structured(request, CompactionDigest)
        return digest
