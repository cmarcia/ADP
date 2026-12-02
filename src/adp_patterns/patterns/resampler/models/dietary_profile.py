"""User dietary profile defining allergen exclusions, macro bounds, and pantry context."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DietaryProfile(BaseModel):
    """Immutable nutritional and allergen specification for meal plan generation."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    forbidden_allergens: tuple[str, ...] = ()
    min_kcal: int = Field(ge=0)
    max_kcal: int = Field(ge=0)
    min_protein_g: int = Field(ge=0)
    max_net_carbs_g: int = Field(ge=0)
    pantry_ingredients: tuple[str, ...] = ()
    preferred_cuisines: tuple[str, ...] = ()
    prior_meal_titles: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _validate_calorie_window(self) -> Self:
        """Ensure calorie window lower bound does not exceed upper bound."""
        if self.min_kcal > self.max_kcal:
            raise ValueError(
                f"min_kcal ({self.min_kcal}) must be less than or equal to "
                f"max_kcal ({self.max_kcal})."
            )
        return self
