"""Reusable LLM-backed policy judge emitting structured GuardrailEvaluation verdicts."""

from collections.abc import Callable

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.guardrail.models import GuardrailEvaluation


class PolicyJudgeElement[InputT](IntelligentElement[InputT, GuardrailEvaluation]):
    """Stateless semantic evaluator that judges an input against a focused policy rubric."""

    def __init__(
        self,
        name: str,
        llm_client: LLMClient,
        policy_rubric: str,
        prompt_builder: Callable[[InputT], str],
        *,
        task_tag: str = "guardrail_policy_judge",
        temperature: float = 0.0,
        max_output_tokens: int | None = 512,
    ) -> None:
        system_instruction = (
            "You are a strict marketplace trust and safety policy evaluator.\n"
            "Evaluate the submitted content ONLY against the policy rubric below.\n"
            "Return a structured JSON object matching GuardrailEvaluation with:\n"
            "- passed: boolean (true only if zero policies are violated)\n"
            "- violated_policies: list of uppercase policy codes violated (empty if passed)\n"
            "- internal_reason: concise internal diagnostic explanation for audit logs\n"
            "- confidence: float between 0.0 and 1.0\n\n"
            f"POLICY RUBRIC:\n{policy_rubric}"
        )
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=system_instruction,
            prompt_builder=prompt_builder,
            response_schema=GuardrailEvaluation,
            task_tag=task_tag,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        self.policy_rubric = policy_rubric
