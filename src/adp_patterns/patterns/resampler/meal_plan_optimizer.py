"""End-to-end Food & Nutrition Tech orchestrator demonstrating all three Resampler modes."""

from adp_patterns.core import LLMClient
from adp_patterns.patterns.guardrail import (
    GuardrailBoundary,
    GuardrailOutcome,
    SequentialGuardrail,
)
from adp_patterns.patterns.resampler.input_stochastic_resampler import InputStochasticResampler
from adp_patterns.patterns.resampler.meal_plan_generator import MealPlanGenerator
from adp_patterns.patterns.resampler.meal_safety_evaluator import MealSafetyEvaluator
from adp_patterns.patterns.resampler.models import (
    DietaryProfile,
    MealOptimizationReport,
    MealPlan,
)
from adp_patterns.patterns.resampler.nutritional_constraint_assessor import (
    NutritionalConstraintAssessor,
)
from adp_patterns.patterns.resampler.pantry_subset_augmenter import PantrySubsetAugmenter
from adp_patterns.patterns.resampler.resampler import Resampler
from adp_patterns.patterns.resampler.resampling_failure_error import ResamplingFailureError
from adp_patterns.patterns.resampler.resampling_guardrail import ResamplingGuardrail

DEFAULT_MEAL_GUARDRAIL_BLOCK_MESSAGE = (
    "We could not generate a meal plan that meets your safety and nutrition targets right now. "
    "Please review your dietary constraints and try again."
)


def _summarize_augmented_profile(profile: DietaryProfile) -> str:
    """Create a concise telemetry summary of the trial's augmented pantry and cuisine focus."""
    cuisine = profile.preferred_cuisines[0] if profile.preferred_cuisines else "any"
    pantry = ", ".join(profile.pantry_ingredients) if profile.pantry_ingredients else "none"
    return f"cuisine={cuisine} | pantry=[{pantry}]"


class MealPlanOptimizer:
    """Orchestrates standard, guardrail-composed, and input-stochastic meal plan resampling."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        n_max_trials: int = 3,
        generator_temperature: float = 0.7,
        pantry_subset_size: int = 5,
        augmenter_seed: int = 42,
    ) -> None:
        if n_max_trials < 1:
            raise ValueError(f"n_max_trials must be >= 1, got {n_max_trials}.")
        self.llm_client = llm_client
        self.n_max_trials = n_max_trials
        self.generator = MealPlanGenerator(
            llm_client=llm_client,
            temperature=generator_temperature,
        )
        self._pantry_subset_size = pantry_subset_size
        self._augmenter_seed = augmenter_seed

    async def optimize_with_constraints(
        self,
        profile: DietaryProfile,
        *,
        n_max_trials: int | None = None,
    ) -> MealOptimizationReport:
        """Mode 1: Enforce hard allergen and macro invariants via standard Resampler."""
        max_trials = n_max_trials if n_max_trials is not None else self.n_max_trials
        assessor = NutritionalConstraintAssessor(require_novelty=False)
        resampler: Resampler[DietaryProfile, MealPlan] = Resampler(
            name="nutritional_constraint_resampler",
            worker=self.generator,
            assessor=assessor,
            n_max_trials=max_trials,
        )
        try:
            result = await resampler.run(profile)
        except ResamplingFailureError as exc:
            return MealOptimizationReport(
                user_id=profile.user_id,
                mode="constraint_resampler",
                succeeded=False,
                meal_plan=None,
                attempts_used=exc.attempts_used,
                max_trials=exc.max_trials,
                trial_outcomes=exc.trial_outcomes,
                failure_message=str(exc),
            )

        return MealOptimizationReport(
            user_id=profile.user_id,
            mode="constraint_resampler",
            succeeded=True,
            meal_plan=result.output,
            attempts_used=result.attempts_used,
            max_trials=result.max_trials,
            trial_outcomes=result.trial_outcomes,
        )

    async def optimize_with_guardrail(
        self,
        profile: DietaryProfile,
        *,
        boundary: GuardrailBoundary = GuardrailBoundary.USER_FACING,
        generic_block_message: str = DEFAULT_MEAL_GUARDRAIL_BLOCK_MESSAGE,
        n_max_trials: int | None = None,
    ) -> tuple[GuardrailOutcome[MealPlan], MealOptimizationReport]:
        """Mode 2: Compose Chapter 4 SequentialGuardrail inside ResamplingGuardrail."""
        max_trials = n_max_trials if n_max_trials is not None else self.n_max_trials
        evaluator = MealSafetyEvaluator(profile=profile)
        sequential_guardrail: SequentialGuardrail[MealPlan] = SequentialGuardrail(
            name="meal_safety_sequential_guardrail",
            evaluator=evaluator,
            boundary=boundary,
            generic_block_message=generic_block_message,
        )
        resampling_guardrail: ResamplingGuardrail[DietaryProfile, MealPlan] = (
            ResamplingGuardrail(
                name="meal_safety_resampling_guardrail",
                worker=self.generator,
                guardrail=sequential_guardrail,
                n_max_trials=max_trials,
            )
        )
        outcome, trial_outcomes = await resampling_guardrail.run_with_telemetry(profile)
        report = MealOptimizationReport(
            user_id=profile.user_id,
            mode="resampling_guardrail",
            succeeded=outcome.passed,
            meal_plan=outcome.payload,
            attempts_used=len(trial_outcomes),
            max_trials=max_trials,
            trial_outcomes=trial_outcomes,
            failure_message="" if outcome.passed else outcome.feedback,
        )
        return outcome, report

    async def discover_novel_plan(
        self,
        profile: DietaryProfile,
        *,
        n_max_trials: int | None = None,
        seed: int | None = None,
    ) -> MealOptimizationReport:
        """Mode 3: Exploit seeded pantry subsampling to discover a novel, safe meal plan."""
        max_trials = n_max_trials if n_max_trials is not None else self.n_max_trials
        effective_seed = seed if seed is not None else self._augmenter_seed
        augmenter = PantrySubsetAugmenter(
            subset_size=self._pantry_subset_size,
            seed=effective_seed,
        )
        assessor = NutritionalConstraintAssessor(require_novelty=True)
        stochastic_resampler: InputStochasticResampler[DietaryProfile, MealPlan] = (
            InputStochasticResampler(
                name="novel_meal_discovery_resampler",
                worker=self.generator,
                assessor=assessor,
                augmenter=augmenter,
                n_max_trials=max_trials,
                input_summarizer=_summarize_augmented_profile,
            )
        )
        try:
            result = await stochastic_resampler.run(profile)
        except ResamplingFailureError as exc:
            return MealOptimizationReport(
                user_id=profile.user_id,
                mode="input_stochastic_discovery",
                succeeded=False,
                meal_plan=None,
                attempts_used=exc.attempts_used,
                max_trials=exc.max_trials,
                trial_outcomes=exc.trial_outcomes,
                failure_message=str(exc),
            )

        return MealOptimizationReport(
            user_id=profile.user_id,
            mode="input_stochastic_discovery",
            succeeded=True,
            meal_plan=result.output,
            attempts_used=result.attempts_used,
            max_trials=result.max_trials,
            trial_outcomes=result.trial_outcomes,
        )
