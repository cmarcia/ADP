"""Core Resampler pattern: bounded stateless repeated sampling with criterion assessment."""

from adp_patterns.core import Element
from adp_patterns.patterns.resampler.models import (
    AssessmentPair,
    CriterionAssessment,
    ResamplingResult,
    TrialOutcome,
)
from adp_patterns.patterns.resampler.resampling_failure_error import ResamplingFailureError


class Resampler[InputT, OutputT](Element[InputT, ResamplingResult[OutputT]]):
    """Bounded sequential trial loop with independent assessment and zero material feedback."""

    def __init__(
        self,
        name: str,
        worker: Element[InputT, OutputT],
        assessor: Element[AssessmentPair[InputT, OutputT], CriterionAssessment],
        *,
        n_max_trials: int = 3,
    ) -> None:
        if n_max_trials < 1:
            raise ValueError(f"n_max_trials must be >= 1, got {n_max_trials}.")
        super().__init__(name=name)
        self.worker = worker
        self.assessor = assessor
        self.n_max_trials = n_max_trials

    async def run(self, input_data: InputT) -> ResamplingResult[OutputT]:
        """Repeatedly sample worker on identical input_data until assessor passes or budget ends."""
        trial_outcomes: list[TrialOutcome] = []

        for trial_number in range(1, self.n_max_trials + 1):
            candidate = await self.worker.run(input_data)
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
            f"Resampler '{self.name}' exhausted all {self.n_max_trials} trial(s) "
            f"without producing a passing candidate.",
            attempts_used=self.n_max_trials,
            max_trials=self.n_max_trials,
            trial_outcomes=tuple(trial_outcomes),
        )
