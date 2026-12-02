"""End-to-end tests for MealPlanOptimizer and NutritionalConstraintAssessor edge cases."""

import pytest
from pydantic import ValidationError

from adp_patterns.core import MockLLMClient
from adp_patterns.patterns.guardrail import GuardrailBoundary
from adp_patterns.patterns.resampler import (
    AssessmentPair,
    DietaryProfile,
    MealItem,
    MealPlan,
    MealPlanOptimizer,
    NutritionalConstraintAssessor,
    build_resampler_mock_rules,
)


def _sample_profile(user_id: str = "user-athlete-01") -> DietaryProfile:
    return DietaryProfile(
        user_id=user_id,
        forbidden_allergens=("peanut", "shellfish"),
        min_kcal=1800,
        max_kcal=2100,
        min_protein_g=130,
        max_net_carbs_g=55,
        pantry_ingredients=(
            "chicken breast",
            "salmon fillet",
            "smoked trout",
            "turkey breast",
            "eggs",
            "spinach",
            "fennel",
            "cucumber",
            "broccoli",
            "dill",
            "olive oil",
        ),
        preferred_cuisines=("Mediterranean", "Nordic", "Japanese"),
        prior_meal_titles=("Mediterranean Grilled Chicken Day",),
    )


async def test_optimizer_mode_1_constraints_converges_and_preserves_zero_feedback() -> None:
    client = MockLLMClient(rules=build_resampler_mock_rules())
    optimizer = MealPlanOptimizer(llm_client=client, n_max_trials=3)

    report = await optimizer.optimize_with_constraints(_sample_profile("user-athlete-01"))

    assert report.succeeded is True
    assert report.mode == "constraint_resampler"
    assert report.attempts_used == 2
    assert report.meal_plan is not None
    assert "peanut" not in report.meal_plan.all_allergens
    assert 1800 <= report.meal_plan.total_kcal <= 2100
    assert report.meal_plan.total_protein_g >= 130
    assert report.meal_plan.total_net_carbs_g <= 55
    assert [t.passed for t in report.trial_outcomes] == [False, True]
    assert "allergen_violation" in report.trial_outcomes[0].failed_criteria
    assert len(client.calls) == 2
    assert client.calls[0].prompt == client.calls[1].prompt


async def test_optimizer_mode_1_impossible_profile_returns_failed_report() -> None:
    client = MockLLMClient(rules=build_resampler_mock_rules())
    optimizer = MealPlanOptimizer(llm_client=client, n_max_trials=3)
    impossible_profile = DietaryProfile(
        user_id="user-impossible-01",
        forbidden_allergens=("peanut",),
        min_kcal=1200,
        max_kcal=1300,
        min_protein_g=260,
        max_net_carbs_g=15,
    )

    report = await optimizer.optimize_with_constraints(impossible_profile)

    assert report.succeeded is False
    assert report.meal_plan is None
    assert report.attempts_used == 3
    assert len(report.trial_outcomes) == 3
    assert "exhausted" in report.failure_message.lower()


async def test_optimizer_mode_2_guardrail_pass_and_redacted_block() -> None:
    client = MockLLMClient(rules=build_resampler_mock_rules())
    optimizer = MealPlanOptimizer(llm_client=client, n_max_trials=3)

    pass_outcome, pass_report = await optimizer.optimize_with_guardrail(
        _sample_profile("user-guardrail-pass"),
        boundary=GuardrailBoundary.USER_FACING,
    )
    assert pass_outcome.passed is True
    assert pass_outcome.payload is not None
    assert pass_report.succeeded is True
    assert pass_report.attempts_used == 2

    block_profile = DietaryProfile(
        user_id="user-guardrail-block",
        forbidden_allergens=("peanut", "dairy", "gluten"),
        min_kcal=1700,
        max_kcal=2000,
        min_protein_g=130,
        max_net_carbs_g=45,
    )
    block_outcome, block_report = await optimizer.optimize_with_guardrail(
        block_profile,
        boundary=GuardrailBoundary.USER_FACING,
    )
    assert block_outcome.passed is False
    assert block_outcome.payload is None
    assert block_outcome.violated_policies == ()
    assert block_report.succeeded is False
    assert block_report.attempts_used == 3


async def test_optimizer_mode_3_discover_novel_plan() -> None:
    client = MockLLMClient(rules=build_resampler_mock_rules())
    optimizer = MealPlanOptimizer(llm_client=client, n_max_trials=3)

    report = await optimizer.discover_novel_plan(_sample_profile("user-explorer-01"))

    assert report.succeeded is True
    assert report.mode == "input_stochastic_discovery"
    assert report.attempts_used == 2
    assert report.meal_plan is not None
    assert report.meal_plan.title != "Mediterranean Grilled Chicken Day"
    assert report.trial_outcomes[0].failed_criteria == ("novelty_violation",)
    assert report.trial_outcomes[0].input_summary is not None
    assert report.trial_outcomes[1].input_summary is not None
    assert report.trial_outcomes[0].input_summary != report.trial_outcomes[1].input_summary
    # Input-stochastic resampling intentionally varies the prompt across trials.
    assert client.calls[0].prompt != client.calls[1].prompt


async def test_nutritional_constraint_assessor_edge_cases() -> None:
    profile = _sample_profile()
    assessor = NutritionalConstraintAssessor(require_novelty=True)

    # 1. Empty meal plan
    empty_plan = MealPlan(title="Empty Day", cuisine="None", meals=())
    empty_res = await assessor.run(AssessmentPair(input_data=profile, output_data=empty_plan))
    assert empty_res.passed is False
    assert "empty_meal_plan" in empty_res.failed_criteria

    # 2. Hidden allergen in ingredient string even when allergens tuple is empty
    hidden_allergen_plan = MealPlan(
        title="Fresh Novel Plan",
        cuisine="Asian",
        meals=(
            MealItem(
                name="Noodle Bowl",
                meal_type="dinner",
                ingredients=("chicken", "thai peanut sauce", "cabbage"),
                allergens=(),
                calories_kcal=1900,
                protein_g=140,
                net_carbs_g=40,
            ),
        ),
    )
    allergen_res = await assessor.run(
        AssessmentPair(input_data=profile, output_data=hidden_allergen_plan)
    )
    assert allergen_res.passed is False
    assert "allergen_violation" in allergen_res.failed_criteria

    # 3. Calorie overage, low protein, high net carbs, and duplicate title all caught together
    bad_macros_plan = MealPlan(
        title="mediterranean grilled chicken day",
        cuisine="Mediterranean",
        meals=(
            MealItem(
                name="Pasta Feast",
                meal_type="dinner",
                ingredients=("pasta", "olive oil"),
                allergens=(),
                calories_kcal=2500,
                protein_g=50,
                net_carbs_g=180,
            ),
        ),
    )
    macro_res = await assessor.run(
        AssessmentPair(input_data=profile, output_data=bad_macros_plan)
    )
    assert macro_res.passed is False
    assert set(macro_res.failed_criteria) == {
        "calories_above_max",
        "protein_below_min",
        "net_carbs_above_max",
        "novelty_violation",
    }

    # 4. Calories below min_kcal
    under_kcal_plan = MealPlan(
        title="Too Light Day",
        cuisine="Mediterranean",
        meals=(
            MealItem(
                name="Light Chicken",
                meal_type="lunch",
                ingredients=("chicken",),
                allergens=(),
                calories_kcal=1100,
                protein_g=140,
                net_carbs_g=10,
            ),
        ),
    )
    under_res = await assessor.run(
        AssessmentPair(input_data=profile, output_data=under_kcal_plan)
    )
    assert under_res.passed is False
    assert under_res.failed_criteria == ("calories_below_min",)


def test_dietary_profile_validates_calorie_window() -> None:
    with pytest.raises(ValidationError):
        DietaryProfile(
            user_id="bad-kcal",
            min_kcal=2500,
            max_kcal=1800,
            min_protein_g=100,
            max_net_carbs_g=50,
        )
