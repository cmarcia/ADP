"""Stochastic structured IntelligentElement that generates daily MealPlan candidates."""

from adp_patterns.core import IntelligentElement, LLMClient
from adp_patterns.patterns.resampler.models import DietaryProfile, MealPlan

MEAL_PLAN_SYSTEM_INSTRUCTION = (
    "You are a clinical nutritionist AI designing allergen-safe daily meal plans. "
    "Return strictly valid JSON matching the MealPlan schema. "
    "Never include any forbidden allergen in ingredients or allergen tags. "
    "Ensure total daily calories stay strictly within [min_kcal, max_kcal], "
    "total protein meets or exceeds min_protein_g, and total net carbs stay at or below "
    "max_net_carbs_g. Avoid repeating titles listed in prior_meal_titles."
)


def _build_meal_plan_prompt(profile: DietaryProfile) -> str:
    """Render a DietaryProfile into a concise, deterministic generation prompt."""
    allergens = ", ".join(profile.forbidden_allergens) or "none"
    pantry = ", ".join(profile.pantry_ingredients) or "chef choice"
    cuisines = ", ".join(profile.preferred_cuisines) or "any"
    prior_titles = ", ".join(profile.prior_meal_titles) or "none"

    return (
        f"User ID: {profile.user_id}\n"
        f"Forbidden Allergens: {allergens}\n"
        f"Daily Calorie Target: {profile.min_kcal}-{profile.max_kcal} kcal\n"
        f"Minimum Daily Protein: {profile.min_protein_g}g\n"
        f"Maximum Daily Net Carbs: {profile.max_net_carbs_g}g\n"
        f"Available Pantry Ingredients: {pantry}\n"
        f"Preferred Cuisines: {cuisines}\n"
        f"Prior Meal Plan Titles to Avoid: {prior_titles}\n"
        "Generate a complete daily MealPlan with breakfast, lunch, dinner, and snack items."
    )


class MealPlanGenerator(IntelligentElement[DietaryProfile, MealPlan]):
    """Stochastic IntelligentElement producing structured MealPlan candidates."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "meal_plan_generator",
        temperature: float = 0.7,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=MEAL_PLAN_SYSTEM_INSTRUCTION,
            prompt_builder=_build_meal_plan_prompt,
            response_schema=MealPlan,
            task_tag="meal_plan_generation",
            temperature=temperature,
        )
