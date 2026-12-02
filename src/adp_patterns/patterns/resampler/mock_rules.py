"""Pure factory for deterministic MockRule definitions powering Pattern 03 (Resampler)."""

import json

from adp_patterns.core.models import MockRule


def _meal_plan_json(
    *,
    title: str,
    cuisine: str,
    meals: list[dict[str, object]],
    preparation_notes: str = "",
) -> str:
    """Serialize a MealPlan dictionary to compact JSON for MockRule payloads."""
    return json.dumps(
        {
            "title": title,
            "cuisine": cuisine,
            "meals": meals,
            "preparation_notes": preparation_notes,
        }
    )


def build_resampler_mock_rules() -> tuple[MockRule, ...]:
    """Return deterministic sequential MockRule definitions for all Resampler scenarios."""
    # Scenario 1 (user-athlete-01): Trial 1 violates peanut allergen + net carbs; Trial 2 passes.
    athlete_trial_1 = _meal_plan_json(
        title="Thai Peanut Crunch Power Day",
        cuisine="Thai",
        meals=[
            {
                "name": "Greek Yogurt Berry Bowl",
                "meal_type": "breakfast",
                "ingredients": ["greek yogurt", "blueberries", "chia seeds"],
                "allergens": ["dairy"],
                "calories_kcal": 480,
                "protein_g": 38,
                "net_carbs_g": 24,
                "fat_g": 14,
            },
            {
                "name": "Crispy Chicken Thai Peanut Noodle Salad",
                "meal_type": "lunch",
                "ingredients": ["chicken breast", "rice noodles", "thai peanut sauce", "cabbage"],
                "allergens": ["peanut"],
                "calories_kcal": 760,
                "protein_g": 54,
                "net_carbs_g": 34,
                "fat_g": 28,
            },
            {
                "name": "Herb Baked Salmon & Asparagus",
                "meal_type": "dinner",
                "ingredients": ["salmon fillet", "asparagus", "olive oil", "lemon"],
                "allergens": ["fish"],
                "calories_kcal": 690,
                "protein_g": 52,
                "net_carbs_g": 10,
                "fat_g": 34,
            },
        ],
        preparation_notes="Batch-prep chicken and asparagus ahead of time.",
    )
    athlete_trial_2 = _meal_plan_json(
        title="Mediterranean Lean Protein Performance Day",
        cuisine="Mediterranean",
        meals=[
            {
                "name": "Spinach Feta Egg White Frittata",
                "meal_type": "breakfast",
                "ingredients": ["egg whites", "whole eggs", "spinach", "olive oil"],
                "allergens": ["egg"],
                "calories_kcal": 460,
                "protein_g": 42,
                "net_carbs_g": 8,
                "fat_g": 22,
            },
            {
                "name": "Lemon Oregano Chicken & Zucchini Bowl",
                "meal_type": "lunch",
                "ingredients": ["chicken breast", "zucchini", "cucumber", "olive oil", "oregano"],
                "allergens": [],
                "calories_kcal": 620,
                "protein_g": 56,
                "net_carbs_g": 14,
                "fat_g": 24,
            },
            {
                "name": "Garlic Herb Salmon & Roasted Broccoli",
                "meal_type": "dinner",
                "ingredients": ["salmon fillet", "broccoli", "garlic", "lemon", "olive oil"],
                "allergens": ["fish"],
                "calories_kcal": 640,
                "protein_g": 44,
                "net_carbs_g": 12,
                "fat_g": 34,
            },
            {
                "name": "Roasted Turkey & Celery Roll-Ups",
                "meal_type": "snack",
                "ingredients": ["turkey breast", "celery", "avocado"],
                "allergens": [],
                "calories_kcal": 230,
                "protein_g": 22,
                "net_carbs_g": 6,
                "fat_g": 11,
            },
        ],
        preparation_notes="100% peanut-free and shellfish-free preparation.",
    )

    # Scenario 2A (user-guardrail-pass): Trial 1 violates shellfish allergen; Trial 2 passes.
    guardrail_pass_trial_1 = _meal_plan_json(
        title="Coastal Garlic Shrimp & Greens Day",
        cuisine="Coastal",
        meals=[
            {
                "name": "Smoked Salmon Avocado Omelette",
                "meal_type": "breakfast",
                "ingredients": ["eggs", "smoked salmon", "avocado", "chives"],
                "allergens": ["egg", "fish"],
                "calories_kcal": 540,
                "protein_g": 40,
                "net_carbs_g": 8,
                "fat_g": 34,
            },
            {
                "name": "Garlic Butter Shrimp Zoodle Skillet",
                "meal_type": "lunch",
                "ingredients": ["shrimp", "zucchini", "garlic", "olive oil"],
                "allergens": ["shellfish"],
                "calories_kcal": 640,
                "protein_g": 52,
                "net_carbs_g": 14,
                "fat_g": 28,
            },
            {
                "name": "Grilled Chicken & Roasted Cauliflower",
                "meal_type": "dinner",
                "ingredients": ["chicken breast", "cauliflower", "rosemary", "olive oil"],
                "allergens": [],
                "calories_kcal": 710,
                "protein_g": 54,
                "net_carbs_g": 16,
                "fat_g": 32,
            },
        ],
        preparation_notes="Quick stovetop meals under 25 minutes.",
    )
    guardrail_pass_trial_2 = _meal_plan_json(
        title="Clean Harvest Poultry & Cod Day",
        cuisine="Mediterranean",
        meals=[
            {
                "name": "Turkey Sausage & Kale Scramble",
                "meal_type": "breakfast",
                "ingredients": ["eggs", "turkey breast", "kale", "olive oil"],
                "allergens": ["egg"],
                "calories_kcal": 520,
                "protein_g": 44,
                "net_carbs_g": 9,
                "fat_g": 26,
            },
            {
                "name": "Lemon Caper Baked Cod & Green Beans",
                "meal_type": "lunch",
                "ingredients": ["cod fillet", "green beans", "capers", "olive oil", "lemon"],
                "allergens": ["fish"],
                "calories_kcal": 620,
                "protein_g": 50,
                "net_carbs_g": 13,
                "fat_g": 26,
            },
            {
                "name": "Grilled Herb Chicken & Brussels Sprouts",
                "meal_type": "dinner",
                "ingredients": ["chicken breast", "brussels sprouts", "thyme", "olive oil"],
                "allergens": [],
                "calories_kcal": 760,
                "protein_g": 56,
                "net_carbs_g": 16,
                "fat_g": 34,
            },
        ],
        preparation_notes="Verified shellfish-free and peanut-free kitchen prep.",
    )

    # Scenario 2B (user-guardrail-block): Every trial violates allergen/macro constraints.
    guardrail_block_trial = _meal_plan_json(
        title="Creamy Alfredo & Peanut Satay Indulgence",
        cuisine="Fusion",
        meals=[
            {
                "name": "Loaded Cream Cheese Bagel",
                "meal_type": "breakfast",
                "ingredients": ["wheat bagel", "cream cheese", "butter"],
                "allergens": ["dairy", "gluten"],
                "calories_kcal": 780,
                "protein_g": 18,
                "net_carbs_g": 82,
                "fat_g": 34,
            },
            {
                "name": "Peanut Satay Chicken Pasta",
                "meal_type": "lunch",
                "ingredients": ["chicken breast", "wheat pasta", "peanut sauce"],
                "allergens": ["peanut", "gluten"],
                "calories_kcal": 960,
                "protein_g": 42,
                "net_carbs_g": 78,
                "fat_g": 42,
            },
        ],
        preparation_notes="High-carb comfort menu.",
    )

    # Scenario 3 (user-explorer-01): Trial 1 repeats a prior meal title; Trial 2 is novel + valid.
    explorer_trial_1 = _meal_plan_json(
        title="Mediterranean Grilled Chicken Day",
        cuisine="Mediterranean",
        meals=[
            {
                "name": "Herbed Egg & Spinach Plate",
                "meal_type": "breakfast",
                "ingredients": ["eggs", "spinach", "olive oil"],
                "allergens": ["egg"],
                "calories_kcal": 490,
                "protein_g": 36,
                "net_carbs_g": 8,
                "fat_g": 28,
            },
            {
                "name": "Grilled Chicken Cucumber Salad",
                "meal_type": "lunch",
                "ingredients": ["chicken breast", "cucumber", "olive oil", "lemon"],
                "allergens": [],
                "calories_kcal": 680,
                "protein_g": 56,
                "net_carbs_g": 14,
                "fat_g": 28,
            },
            {
                "name": "Lemon Thyme Salmon & Zucchini",
                "meal_type": "dinner",
                "ingredients": ["salmon fillet", "zucchini", "olive oil", "thyme"],
                "allergens": ["fish"],
                "calories_kcal": 730,
                "protein_g": 48,
                "net_carbs_g": 14,
                "fat_g": 38,
            },
        ],
        preparation_notes="Classic repeatable baseline plan.",
    )
    explorer_trial_2 = _meal_plan_json(
        title="Nordic Dill Salmon & Roasted Fennel Day",
        cuisine="Nordic",
        meals=[
            {
                "name": "Dill Egg & Smoked Trout Skillet",
                "meal_type": "breakfast",
                "ingredients": ["eggs", "smoked trout", "dill", "spinach"],
                "allergens": ["egg", "fish"],
                "calories_kcal": 510,
                "protein_g": 42,
                "net_carbs_g": 7,
                "fat_g": 28,
            },
            {
                "name": "Seared Turkey & Shaved Fennel Slaw",
                "meal_type": "lunch",
                "ingredients": ["turkey breast", "fennel", "cucumber", "olive oil", "lemon"],
                "allergens": [],
                "calories_kcal": 640,
                "protein_g": 54,
                "net_carbs_g": 15,
                "fat_g": 24,
            },
            {
                "name": "Pan-Roasted Salmon & Charred Broccoli",
                "meal_type": "dinner",
                "ingredients": ["salmon fillet", "broccoli", "dill", "olive oil"],
                "allergens": ["fish"],
                "calories_kcal": 760,
                "protein_g": 50,
                "net_carbs_g": 14,
                "fat_g": 40,
            },
        ],
        preparation_notes="Fresh Nordic pantry combination avoiding prior repeats.",
    )

    # Scenario 4 (user-impossible-01): Always fails impossible protein/calorie budget.
    impossible_trial = _meal_plan_json(
        title="Light Garden Protein Plate",
        cuisine="Mediterranean",
        meals=[
            {
                "name": "Egg White Omelette",
                "meal_type": "breakfast",
                "ingredients": ["egg whites", "spinach"],
                "allergens": ["egg"],
                "calories_kcal": 380,
                "protein_g": 48,
                "net_carbs_g": 6,
                "fat_g": 6,
            },
            {
                "name": "Poached Chicken Salad",
                "meal_type": "lunch",
                "ingredients": ["chicken breast", "arugula", "olive oil"],
                "allergens": [],
                "calories_kcal": 520,
                "protein_g": 58,
                "net_carbs_g": 10,
                "fat_g": 18,
            },
            {
                "name": "Grilled Cod & Asparagus",
                "meal_type": "dinner",
                "ingredients": ["cod fillet", "asparagus", "lemon"],
                "allergens": ["fish"],
                "calories_kcal": 360,
                "protein_g": 46,
                "net_carbs_g": 8,
                "fat_g": 6,
            },
        ],
        preparation_notes="Lean high-protein day still short of extreme target.",
    )

    return (
        MockRule(
            task_tag="meal_plan_generation",
            prompt_contains="user-athlete-01",
            responses=(athlete_trial_1, athlete_trial_2),
        ),
        MockRule(
            task_tag="meal_plan_generation",
            prompt_contains="user-guardrail-pass",
            responses=(guardrail_pass_trial_1, guardrail_pass_trial_2),
        ),
        MockRule(
            task_tag="meal_plan_generation",
            prompt_contains="user-guardrail-block",
            responses=(guardrail_block_trial,),
        ),
        MockRule(
            task_tag="meal_plan_generation",
            prompt_contains="user-explorer-01",
            responses=(explorer_trial_1, explorer_trial_2),
        ),
        MockRule(
            task_tag="meal_plan_generation",
            prompt_contains="user-impossible-01",
            responses=(impossible_trial,),
        ),
    )
