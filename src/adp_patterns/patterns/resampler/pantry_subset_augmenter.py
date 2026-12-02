"""Stateless seeded pantry subset augmenter for Input-Stochastic Resampling."""

import random

from adp_patterns.patterns.resampler.models import DietaryProfile


class PantrySubsetAugmenter:
    """Subsamples and shuffles pantry ingredients per trial using an isolated seeded RNG."""

    def __init__(self, *, subset_size: int = 5, seed: int = 42) -> None:
        if subset_size < 1:
            raise ValueError(f"subset_size must be >= 1, got {subset_size}.")
        self.subset_size = subset_size
        self.seed = seed

    def __call__(self, profile: DietaryProfile, trial_number: int) -> DietaryProfile:
        """Return a trial-specific DietaryProfile with seeded pantry subset and cuisine."""
        rng = random.Random(self.seed + trial_number)

        if profile.pantry_ingredients:
            sample_count = min(self.subset_size, len(profile.pantry_ingredients))
            sampled_pantry = tuple(rng.sample(list(profile.pantry_ingredients), k=sample_count))
        else:
            sampled_pantry = ()

        if profile.preferred_cuisines:
            shift = (trial_number - 1) % len(profile.preferred_cuisines)
            rotated_cuisines = (
                profile.preferred_cuisines[shift:] + profile.preferred_cuisines[:shift]
            )
        else:
            rotated_cuisines = ()

        return profile.model_copy(
            update={
                "pantry_ingredients": sampled_pantry,
                "preferred_cuisines": rotated_cuisines,
            }
        )
