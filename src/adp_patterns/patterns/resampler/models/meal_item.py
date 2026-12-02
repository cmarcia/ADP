"""Individual meal item within a daily meal plan."""

from pydantic import BaseModel, ConfigDict, Field


class MealItem(BaseModel):
    """Structured nutritional breakdown of a single meal or snack."""

    model_config = ConfigDict(frozen=True)

    name: str
    meal_type: str
    ingredients: tuple[str, ...] = ()
    allergens: tuple[str, ...] = ()
    calories_kcal: int = Field(ge=0)
    protein_g: int = Field(ge=0)
    net_carbs_g: int = Field(ge=0)
    fat_g: int = Field(default=0, ge=0)
