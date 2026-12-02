"""Deterministic nutritional and allergen constraint assessor for MealPlan candidates."""

from adp_patterns.core import Element
from adp_patterns.patterns.resampler.models import (
    AssessmentPair,
    CriterionAssessment,
    DietaryProfile,
    MealPlan,
)


class NutritionalConstraintAssessor(
    Element[AssessmentPair[DietaryProfile, MealPlan], CriterionAssessment]
):
    """Verifies zero forbidden allergens, macro bounds, and optional meal title novelty."""

    def __init__(
        self,
        name: str = "nutritional_constraint_assessor",
        *,
        require_novelty: bool = False,
    ) -> None:
        super().__init__(name=name)
        self.require_novelty = require_novelty

    async def run(
        self,
        input_data: AssessmentPair[DietaryProfile, MealPlan],
    ) -> CriterionAssessment:
        """Deterministically evaluate a MealPlan against the user's original DietaryProfile."""
        profile = input_data.input_data
        plan = input_data.output_data

        failed_criteria: list[str] = []
        reasons: list[str] = []

        if not plan.meals:
            failed_criteria.append("empty_meal_plan")
            reasons.append("Meal plan contains zero meals.")

        detected_allergens = self._find_forbidden_allergens(profile, plan)
        if detected_allergens:
            failed_criteria.append("allergen_violation")
            reasons.append(
                f"Detected forbidden allergen(s): {', '.join(detected_allergens)}."
            )

        if plan.total_kcal < profile.min_kcal:
            failed_criteria.append("calories_below_min")
            reasons.append(
                f"Total calories {plan.total_kcal} kcal is below minimum {profile.min_kcal} kcal."
            )
        elif plan.total_kcal > profile.max_kcal:
            failed_criteria.append("calories_above_max")
            reasons.append(
                f"Total calories {plan.total_kcal} kcal exceeds maximum {profile.max_kcal} kcal."
            )

        if plan.total_protein_g < profile.min_protein_g:
            failed_criteria.append("protein_below_min")
            reasons.append(
                f"Total protein {plan.total_protein_g}g is below minimum {profile.min_protein_g}g."
            )

        if plan.total_net_carbs_g > profile.max_net_carbs_g:
            failed_criteria.append("net_carbs_above_max")
            reasons.append(
                f"Total net carbs {plan.total_net_carbs_g}g exceeds maximum "
                f"{profile.max_net_carbs_g}g."
            )

        if self.require_novelty:
            prior_titles = {title.strip().lower() for title in profile.prior_meal_titles}
            if plan.title.strip().lower() in prior_titles:
                failed_criteria.append("novelty_violation")
                reasons.append(
                    f"Meal plan title {plan.title!r} repeats a previously served plan."
                )

        if failed_criteria:
            return CriterionAssessment(
                passed=False,
                failed_criteria=tuple(failed_criteria),
                reason=" ".join(reasons),
            )

        return CriterionAssessment(
            passed=True,
            failed_criteria=(),
            reason=(
                f"All nutritional constraints satisfied "
                f"({plan.total_kcal} kcal, {plan.total_protein_g}g protein, "
                f"{plan.total_net_carbs_g}g net carbs)."
            ),
        )

    @staticmethod
    def _find_forbidden_allergens(
        profile: DietaryProfile,
        plan: MealPlan,
    ) -> tuple[str, ...]:
        """Detect forbidden allergens across both explicit allergen tags and ingredient strings."""
        forbidden = [a.strip().lower() for a in profile.forbidden_allergens if a.strip()]
        if not forbidden:
            return ()

        declared_allergens = plan.all_allergens
        lowered_ingredients = [ing.strip().lower() for ing in plan.all_ingredients]

        found: list[str] = []
        for allergen in forbidden:
            stem = allergen[:-1] if len(allergen) > 3 and allergen.endswith("s") else allergen
            tag_hit = any(allergen in tag or stem in tag for tag in declared_allergens)
            ingredient_hit = any(
                allergen in ingredient or stem in ingredient
                for ingredient in lowered_ingredients
            )
            if tag_hit or ingredient_hit:
                found.append(allergen)
        return tuple(sorted(set(found)))
