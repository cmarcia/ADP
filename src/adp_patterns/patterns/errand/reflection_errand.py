"""Reflection Errand variant for binary pass/fail faithfulness verification."""

from adp_patterns.core import Element, LLMClient, LLMRequest
from adp_patterns.patterns.errand.models import ReflectionInput, ReflectionVerdict


class ReflectionErrand(Element[ReflectionInput, ReflectionVerdict]):
    """Evaluates a candidate output against source ground truth and explicit criteria."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        *,
        system_instruction: str = (
            "You are a strict verification gatekeeper. Compare the candidate output "
            "against the verified source context and every acceptance criterion. "
            "Return passed=true ONLY if every criterion is satisfied with zero fabrications "
            "or omitted breaking-change warnings; otherwise return passed=false and list "
            "every concrete issue."
        ),
        task_tag: str = "reflection_verdict",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(name=name)
        self._llm_client = llm_client
        self._system_instruction = system_instruction
        self._task_tag = task_tag
        self._temperature = temperature

    async def run(self, input_data: ReflectionInput) -> ReflectionVerdict:
        """Verify candidate_output against source_context and return ReflectionVerdict."""
        criteria_block = "\n".join(f"- {item}" for item in input_data.criteria)
        prompt = (
            f"VERIFIED SOURCE CONTEXT:\n{input_data.source_context}\n\n"
            f"ACCEPTANCE CRITERIA:\n{criteria_block}\n\n"
            f"CANDIDATE OUTPUT TO VERIFY:\n{input_data.candidate_output}"
        )
        request = LLMRequest(
            prompt=prompt,
            system_instruction=self._system_instruction,
            task_tag=self._task_tag,
            temperature=self._temperature,
        )
        verdict, _ = await self._llm_client.generate_structured(
            request,
            ReflectionVerdict,
        )
        return verdict
