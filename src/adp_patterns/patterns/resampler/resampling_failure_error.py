"""Domain exception raised when a Resampler exhausts its bounded trial budget."""

from collections.abc import Sequence

from adp_patterns.core.errors import ADPError
from adp_patterns.patterns.resampler.models.trial_outcome import TrialOutcome


class ResamplingFailureError(ADPError):
    """Raised when no candidate satisfies the criterion within n_max_trials attempts."""

    def __init__(
        self,
        message: str,
        *,
        attempts_used: int,
        max_trials: int,
        trial_outcomes: Sequence[TrialOutcome] = (),
    ) -> None:
        super().__init__(message)
        self.attempts_used = attempts_used
        self.max_trials = max_trials
        self.trial_outcomes: tuple[TrialOutcome, ...] = tuple(trial_outcomes)
