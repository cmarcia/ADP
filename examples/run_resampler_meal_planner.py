"""Runnable CLI example for Pattern 03: Resampler (Allergen-Safe Meal Plan Optimizer)."""

import argparse
import asyncio
from collections.abc import Sequence

from adp_patterns.core import AppConfig, LLMClientFactory, MockLLMClient
from adp_patterns.patterns.guardrail import GuardrailBoundary, GuardrailOutcome
from adp_patterns.patterns.resampler import (
    DietaryProfile,
    MealOptimizationReport,
    MealPlan,
    MealPlanOptimizer,
    NutritionalConstraintAssessor,
    Resampler,
    ResamplingFailureError,
    build_resampler_mock_rules,
)


def build_demo_profiles() -> dict[str, DietaryProfile]:
    """Construct the DietaryProfile inputs for all four Resampler demo scenarios."""
    return {
        "athlete_constraints": DietaryProfile(
            user_id="user-athlete-01",
            forbidden_allergens=("peanut", "shellfish"),
            min_kcal=1800,
            max_kcal=2100,
            min_protein_g=130,
            max_net_carbs_g=55,
            pantry_ingredients=(
                "chicken breast",
                "salmon fillet",
                "egg whites",
                "spinach",
                "broccoli",
                "zucchini",
                "olive oil",
            ),
            preferred_cuisines=("Mediterranean", "Thai"),
        ),
        "guardrail_pass": DietaryProfile(
            user_id="user-guardrail-pass",
            forbidden_allergens=("peanut", "shellfish"),
            min_kcal=1800,
            max_kcal=2100,
            min_protein_g=130,
            max_net_carbs_g=50,
            pantry_ingredients=(
                "cod fillet",
                "chicken breast",
                "turkey breast",
                "eggs",
                "kale",
                "brussels sprouts",
            ),
            preferred_cuisines=("Mediterranean", "Coastal"),
        ),
        "guardrail_block": DietaryProfile(
            user_id="user-guardrail-block",
            forbidden_allergens=("peanut", "dairy", "gluten"),
            min_kcal=1700,
            max_kcal=2000,
            min_protein_g=130,
            max_net_carbs_g=45,
            pantry_ingredients=("chicken breast", "broccoli", "olive oil"),
            preferred_cuisines=("Fusion",),
        ),
        "novel_discovery": DietaryProfile(
            user_id="user-explorer-01",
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
        ),
        "impossible_budget": DietaryProfile(
            user_id="user-impossible-01",
            forbidden_allergens=("peanut",),
            min_kcal=1200,
            max_kcal=1300,
            min_protein_g=260,
            max_net_carbs_g=15,
            pantry_ingredients=("egg whites", "chicken breast", "cod fillet", "spinach"),
            preferred_cuisines=("Mediterranean",),
        ),
    }


def format_report(title: str, report: MealOptimizationReport) -> str:
    """Render a MealOptimizationReport as structured ASCII output."""
    sub_divider = "-" * 78
    lines: list[str] = [
        sub_divider,
        title,
        sub_divider,
        f"User ID        : {report.user_id}",
        f"Mode           : {report.mode}",
        f"Succeeded      : {'YES' if report.succeeded else 'NO'}",
        f"Attempts Used  : {report.attempts_used} / {report.max_trials}",
    ]
    if report.succeeded and report.meal_plan is not None:
        plan = report.meal_plan
        lines.extend(
            [
                f"Selected Plan  : {plan.title} ({plan.cuisine})",
                (
                    f"Daily Totals   : {plan.total_kcal} kcal | "
                    f"{plan.total_protein_g}g protein | "
                    f"{plan.total_net_carbs_g}g net carbs"
                ),
                f"Allergens      : {', '.join(plan.all_allergens) or 'none'}",
            ]
        )
    else:
        lines.append(f"Failure Detail : {report.failure_message}")

    lines.append("Trial Telemetry:")
    for trial in report.trial_outcomes:
        status = "PASS" if trial.passed else "FAIL"
        criteria = ", ".join(trial.failed_criteria) if trial.failed_criteria else "none"
        lines.append(
            f"  [Trial {trial.trial_number}] {status:<4} | "
            f"failed_criteria=[{criteria}] | {trial.reason}"
        )
        if trial.input_summary:
            lines.append(f"            input_summary: {trial.input_summary}")
    return "\n".join(lines)


def format_guardrail_outcome(
    title: str,
    outcome: GuardrailOutcome[MealPlan],
    report: MealOptimizationReport,
) -> str:
    """Render a ResamplingGuardrail outcome alongside its trial telemetry."""
    base = format_report(title, report)
    policies = (
        ", ".join(outcome.violated_policies)
        if outcome.violated_policies
        else "REDACTED / NONE"
    )
    extra = [
        f"Guardrail Pass : {'YES' if outcome.passed else 'NO'}",
        f"Boundary       : {outcome.boundary.value.upper()}",
        f"Policies Shown : {policies}",
        f"Feedback       : {outcome.feedback or 'N/A (Passed)'}",
    ]
    return base + "\n" + "\n".join(extra)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Resampler Meal Plan Optimizer demo."""
    parser = argparse.ArgumentParser(
        description="Run Pattern 03 (Resampler): Allergen-Safe Meal Plan Optimizer."
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force deterministic offline MockLLMClient mode even if GEMINI_API_KEY is set.",
    )
    return parser.parse_args(argv)


async def run_demo(force_mock: bool = False) -> dict[str, MealOptimizationReport]:
    """Execute all four Resampler scenarios and print a structured audit report."""
    config = AppConfig.load(force_mock=force_mock)
    client = LLMClientFactory.create(
        config,
        mock_rules=build_resampler_mock_rules(),
    )
    mode_label = "MOCK (Offline Deterministic)" if config.is_mock_mode else "LIVE (Google Gemini)"
    divider = "=" * 78
    profiles = build_demo_profiles()
    reports: dict[str, MealOptimizationReport] = {}

    try:
        optimizer = MealPlanOptimizer(llm_client=client, n_max_trials=3)

        print(divider)
        print("ADP PATTERN 03: RESAMPLER - ALLERGEN-SAFE MEAL PLAN OPTIMIZER")
        print(divider)
        print(f"Execution Mode : {mode_label}")
        print(f"Model          : {config.model_name}")
        print("")

        # Scenario 1: Standard constraint-enforcing Resampler
        calls_before_s1 = len(client.calls) if isinstance(client, MockLLMClient) else 0
        s1_report = await optimizer.optimize_with_constraints(profiles["athlete_constraints"])
        reports["scenario_1_constraints"] = s1_report
        print(
            format_report(
                "SCENARIO 1: CONSTRAINT-ENFORCING RESAMPLER (CONVERGES ON TRIAL 2)",
                s1_report,
            )
        )
        if isinstance(client, MockLLMClient):
            s1_prompts = [req.prompt for req in client.calls[calls_before_s1:]]
            identical_prompts = len(set(s1_prompts)) == 1 and len(s1_prompts) >= 2
            print(
                f"Zero-Feedback Proof : {len(s1_prompts)} trial(s) sent "
                f"byte-for-byte identical prompt = {identical_prompts}"
            )
        print("")

        # Scenario 2A: ResamplingGuardrail (USER_FACING) passing on retry
        s2a_outcome, s2a_report = await optimizer.optimize_with_guardrail(
            profiles["guardrail_pass"],
            boundary=GuardrailBoundary.USER_FACING,
        )
        reports["scenario_2a_guardrail_pass"] = s2a_report
        print(
            format_guardrail_outcome(
                "SCENARIO 2A: RESAMPLING GUARDRAIL (USER_FACING - RECOVERS ON TRIAL 2)",
                s2a_outcome,
                s2a_report,
            )
        )
        print("")

        # Scenario 2B: ResamplingGuardrail (USER_FACING) graceful redacted block on exhaustion
        s2b_outcome, s2b_report = await optimizer.optimize_with_guardrail(
            profiles["guardrail_block"],
            boundary=GuardrailBoundary.USER_FACING,
        )
        reports["scenario_2b_guardrail_block"] = s2b_report
        print(
            format_guardrail_outcome(
                "SCENARIO 2B: RESAMPLING GUARDRAIL (USER_FACING - GRACEFUL REDACTED BLOCK)",
                s2b_outcome,
                s2b_report,
            )
        )
        print("")

        # Scenario 3: InputStochasticResampler with PantrySubsetAugmenter for novelty discovery
        s3_report = await optimizer.discover_novel_plan(profiles["novel_discovery"])
        reports["scenario_3_stochastic_discovery"] = s3_report
        print(
            format_report(
                "SCENARIO 3: INPUT-STOCHASTIC RESAMPLER (NOVEL PANTRY DISCOVERY)",
                s3_report,
            )
        )
        print("")

        # Scenario 4: Hard-failure ResamplingFailureError handling on impossible budget
        hard_resampler: Resampler[DietaryProfile, MealPlan] = Resampler(
            name="impossible_constraint_resampler",
            worker=optimizer.generator,
            assessor=NutritionalConstraintAssessor(require_novelty=False),
            n_max_trials=3,
        )
        try:
            await hard_resampler.run(profiles["impossible_budget"])
            s4_report = MealOptimizationReport(
                user_id=profiles["impossible_budget"].user_id,
                mode="constraint_resampler",
                succeeded=True,
                meal_plan=None,
                attempts_used=1,
                max_trials=3,
            )
        except ResamplingFailureError as exc:
            s4_report = MealOptimizationReport(
                user_id=profiles["impossible_budget"].user_id,
                mode="constraint_resampler",
                succeeded=False,
                meal_plan=None,
                attempts_used=exc.attempts_used,
                max_trials=exc.max_trials,
                trial_outcomes=exc.trial_outcomes,
                failure_message=f"Caught {type(exc).__name__}: {exc}",
            )
        reports["scenario_4_hard_failure"] = s4_report
        print(
            format_report(
                "SCENARIO 4: HARD FAILURE (ResamplingFailureError ON IMPOSSIBLE BUDGET)",
                s4_report,
            )
        )
        print("")
        print(divider)
        print(f"DEMO COMPLETE: Executed {len(reports)} Resampler scenarios.")
        print(divider)
    finally:
        await client.aclose()

    return reports


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint."""
    args = parse_args(argv)
    asyncio.run(run_demo(force_mock=args.mock))


if __name__ == "__main__":
    main()
