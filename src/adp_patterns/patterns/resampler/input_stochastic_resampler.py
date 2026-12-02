"""Input-Stochastic Resampler: varies worker input per trial while assessing against original."""

from collections.abc import Callable

from adp_patterns.core import Element
from adp_patterns.patterns.resampler.models import (
    AssessmentPair,
    CriterionAssessment,
    ResamplingResult,
    TrialOutcome,
)
from adp_patterns.patterns.resampler.resampling_failure_error import ResamplingFailureError


class InputStochasticResampler[InputT, OutputT](Element[InputT, ResamplingResult[OutputT]]):
    """Exploits controlled input perturbation across trials while enforcing original criteria."""

    def __init__(
        self,
        name: str,
        worker: Element[InputT, OutputT],
        assessor: Element[AssessmentPair[InputT, OutputT], CriterionAssessment],
        augmenter: Callable[[InputT, int], InputT],
        *,
        n_max_trials: int = 3,
        input_summarizer: Callable[[InputT], str] | None = None,
    ) -> None:
        if n_max_trials < 1:
            raise ValueError(f"n_max_trials must be >= 1, got {n_max_trials}.")
        super().__init__(name=name)
        self.worker = worker
        self.assessor = assessor
        self._augmenter = augmenter
        self.n_max_trials = n_max_trials
        self._input_summarizer = input_summarizer

    async def run(self, input_data: InputT) -> ResamplingResult[OutputT]:
        """Augment input per trial for exploration, then assess candidate against original input."""
        trial_outcomes: list[TrialOutcome] = []

        for trial_number in range(1, self.n_max_trials + 1):
            augmented_input = self._augmenter(input_data, trial_number)
            input_summary = (
                self._input_summarizer(augmented_input)
                if self._input_summarizer is not None
                else None
            )
            candidate = await self.worker.run(augmented_input)
            assessment = await self.assessor.run(
                AssessmentPair[InputT, OutputT](
                    input_data=input_data,
                    output_data=candidate,
                )
            )
            outcome = TrialOutcome(
                trial_number=trial_number,
                passed=assessment.passed,
                failed_criteria=assessment.failed_criteria,
                reason=assessment.reason,
                input_summary=input_summary,
            )
            trial_outcomes.append(outcome)

            if assessment.passed:
                return ResamplingResult[OutputT](
                    output=candidate,
                    attempts_used=trial_number,
                    max_trials=self.n_max_trials,
                    trial_outcomes=tuple(trial_outcomes),
                )

        raise ResamplingFailureError(
            f"InputStochasticResampler '{self.name}' exhausted all {self.n_max_trials} trial(s) "
            f"without producing a passing candidate.",
            attempts_used=self.n_max_trials,
            max_trials=self.n_max_trials,
            trial_outcomes=tuple(trial_outcomes),
        )
