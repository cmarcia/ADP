"""Guardrail evaluator adapting NutritionalConstraintAssessor to Chapter 4 contracts."""

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail import GuardrailEvaluation
from adp_patterns.patterns.resampler.models import AssessmentPair, DietaryProfile, MealPlan
from adp_patterns.patterns.resampler.nutritional_constraint_assessor import (
    NutritionalConstraintAssessor,
)


class MealSafetyEvaluator(Element[MealPlan, GuardrailEvaluation]):
    """Deterministic evaluator converting MealPlan safety checks into GuardrailEvaluation."""

    def __init__(
        self,
        profile: DietaryProfile,
        *,
        name: str = "meal_safety_evaluator",
        require_novelty: bool = False,
    ) -> None:
        super().__init__(name=name)
        self.profile = profile
        self._assessor = NutritionalConstraintAssessor(require_novelty=require_novelty)

    async def run(self, input_data: MealPlan) -> GuardrailEvaluation:
        """Evaluate a candidate MealPlan and return a structured GuardrailEvaluation."""
        assessment = await self._assessor.run(
            AssessmentPair[DietaryProfile, MealPlan](
                input_data=self.profile,
                output_data=input_data,
            )
        )
        return GuardrailEvaluation(
            passed=assessment.passed,
            violated_policies=assessment.failed_criteria,
            internal_reason=assessment.reason,
            confidence=1.0,
        )
