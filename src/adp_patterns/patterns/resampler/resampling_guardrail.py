"""Resampling Guardrail: composes bounded worker resampling with Chapter 4 SequentialGuardrail."""

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail import GuardrailOutcome, SequentialGuardrail
from adp_patterns.patterns.resampler.models import TrialOutcome


class ResamplingGuardrail[InputT, PayloadT](Element[InputT, GuardrailOutcome[PayloadT]]):
    """Resamples a stochastic worker until a quality/domain SequentialGuardrail passes.

    Note: Use only for quality, formatting, or domain-constraint guardrails. Never wrap
    security, access-control, or confidentiality guardrails in a resampler, as repeated
    trials amplify false-pass breach probability.
    """

    def __init__(
        self,
        name: str,
        worker: Element[InputT, PayloadT],
        guardrail: SequentialGuardrail[PayloadT],
        *,
        n_max_trials: int = 3,
    ) -> None:
        if n_max_trials < 1:
            raise ValueError(f"n_max_trials must be >= 1, got {n_max_trials}.")
        super().__init__(name=name)
        self.worker = worker
        self.guardrail = guardrail
        self.n_max_trials = n_max_trials

    async def run_with_telemetry(
        self,
        input_data: InputT,
    ) -> tuple[GuardrailOutcome[PayloadT], tuple[TrialOutcome, ...]]:
        """Run bounded resampling through SequentialGuardrail and return outcome with telemetry."""
        trial_outcomes: list[TrialOutcome] = []
        last_outcome: GuardrailOutcome[PayloadT] | None = None

        for trial_number in range(1, self.n_max_trials + 1):
            candidate = await self.worker.run(input_data)
            outcome = await self.guardrail.run(candidate)
            last_outcome = outcome

            trial_outcomes.append(
                TrialOutcome(
                    trial_number=trial_number,
                    passed=outcome.passed,
                    failed_criteria=outcome.violated_policies,
                    reason=outcome.feedback,
                )
            )
            if outcome.passed:
                return outcome, tuple(trial_outcomes)

        assert last_outcome is not None
        return last_outcome, tuple(trial_outcomes)

    async def run(self, input_data: InputT) -> GuardrailOutcome[PayloadT]:
        """Run bounded resampling and return either a passing or boundary-safe blocked outcome."""
        outcome, _ = await self.run_with_telemetry(input_data)
        return outcome
