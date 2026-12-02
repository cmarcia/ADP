"""End-to-end report emitted by MealPlanOptimizer across all Resampler modes."""

from pydantic import BaseModel, ConfigDict, Field

from adp_patterns.patterns.resampler.models.meal_plan import MealPlan
from adp_patterns.patterns.resampler.models.trial_outcome import TrialOutcome


class MealOptimizationReport(BaseModel):
    """Immutable summary of a meal plan optimization run and its per-trial telemetry."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    mode: str
    succeeded: bool
    meal_plan: MealPlan | None = None
    attempts_used: int = Field(ge=1)
    max_trials: int = Field(ge=1)
    trial_outcomes: tuple[TrialOutcome, ...] = ()
    failure_message: str = ""
