"""Unit tests for ResamplingGuardrail, InputStochasticResampler, and PantrySubsetAugmenter."""

from collections.abc import Sequence

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.guardrail import (
    GuardrailBoundary,
    GuardrailEvaluation,
    SequentialGuardrail,
)
from adp_patterns.patterns.resampler import (
    AssessmentPair,
    CriterionAssessment,
    DietaryProfile,
    InputStochasticResampler,
    PantrySubsetAugmenter,
    ResamplingFailureError,
    ResamplingGuardrail,
)


class RecordingWorker(Element[str, str]):
    """Worker yielding predetermined candidates while recording every input it sees."""

    def __init__(self, outputs: Sequence[str]) -> None:
        super().__init__(name="recording_worker")
        self._outputs = tuple(outputs)
        self.received_inputs: list[str] = []

    async def run(self, input_data: str) -> str:
        self.received_inputs.append(input_data)
        index = min(len(self.received_inputs) - 1, len(self._outputs) - 1)
        return self._outputs[index]


class KeywordGuardrailEvaluator(Element[str, GuardrailEvaluation]):
    """Deterministic evaluator blocking payloads containing 'unsafe'."""

    def __init__(self) -> None:
        super().__init__(name="keyword_evaluator")

    async def run(self, input_data: str) -> GuardrailEvaluation:
        if "unsafe" in input_data:
            return GuardrailEvaluation(
                passed=False,
                violated_policies=("dietary_allergen_policy",),
                internal_reason="Candidate contained forbidden allergen token.",
            )
        return GuardrailEvaluation(passed=True)


class RecordingAssessor(Element[AssessmentPair[str, str], CriterionAssessment]):
    """Assessor that records pairs and passes when output starts with 'novel:'."""

    def __init__(self) -> None:
        super().__init__(name="recording_assessor")
        self.pairs: list[AssessmentPair[str, str]] = []

    async def run(
        self,
        input_data: AssessmentPair[str, str],
    ) -> CriterionAssessment:
        self.pairs.append(input_data)
        if input_data.output_data.startswith("novel:"):
            return CriterionAssessment(passed=True, reason="Novel candidate accepted.")
        return CriterionAssessment(
            passed=False,
            failed_criteria=("novelty_violation",),
            reason="Candidate repeated prior output.",
        )


async def test_resampling_guardrail_recovers_on_retry() -> None:
    worker = RecordingWorker(("unsafe-trial-1", "safe-trial-2"))
    guardrail: SequentialGuardrail[str] = SequentialGuardrail(
        name="seq_g",
        evaluator=KeywordGuardrailEvaluator(),
        boundary=GuardrailBoundary.USER_FACING,
        generic_block_message="Generic user-safe refusal.",
    )
    resampling_guardrail = ResamplingGuardrail(
        name="rg_pass",
        worker=worker,
        guardrail=guardrail,
        n_max_trials=3,
    )

    outcome, telemetry = await resampling_guardrail.run_with_telemetry("user-prompt")

    assert outcome.passed is True
    assert outcome.payload == "safe-trial-2"
    assert len(telemetry) == 2
    assert [t.passed for t in telemetry] == [False, True]
    assert worker.received_inputs == ["user-prompt", "user-prompt"]


async def test_resampling_guardrail_preserves_user_facing_redaction_on_exhaustion() -> None:
    worker = RecordingWorker(("unsafe-1", "unsafe-2", "unsafe-3"))
    generic_msg = "Cannot fulfill request due to dietary safety rules."
    guardrail: SequentialGuardrail[str] = SequentialGuardrail(
        name="seq_g_user",
        evaluator=KeywordGuardrailEvaluator(),
        boundary=GuardrailBoundary.USER_FACING,
        generic_block_message=generic_msg,
    )
    resampling_guardrail = ResamplingGuardrail(
        name="rg_block",
        worker=worker,
        guardrail=guardrail,
        n_max_trials=3,
    )

    outcome = await resampling_guardrail.run("user-prompt")

    assert outcome.passed is False
    assert outcome.payload is None
    assert outcome.boundary is GuardrailBoundary.USER_FACING
    assert outcome.feedback == generic_msg
    assert outcome.violated_policies == ()
    assert "forbidden allergen token" not in outcome.feedback


async def test_resampling_guardrail_preserves_internal_diagnostics_on_exhaustion() -> None:
    worker = RecordingWorker(("unsafe-1", "unsafe-2"))
    guardrail: SequentialGuardrail[str] = SequentialGuardrail(
        name="seq_g_internal",
        evaluator=KeywordGuardrailEvaluator(),
        boundary=GuardrailBoundary.INTERNAL,
    )
    resampling_guardrail = ResamplingGuardrail(
        name="rg_internal",
        worker=worker,
        guardrail=guardrail,
        n_max_trials=2,
    )

    outcome = await resampling_guardrail.run("internal-prompt")

    assert outcome.passed is False
    assert outcome.payload is None
    assert outcome.violated_policies == ("dietary_allergen_policy",)
    assert "forbidden allergen token" in outcome.feedback


def test_resampling_guardrail_rejects_invalid_max_trials() -> None:
    worker = RecordingWorker(("safe",))
    guardrail: SequentialGuardrail[str] = SequentialGuardrail(
        name="seq_g",
        evaluator=KeywordGuardrailEvaluator(),
    )
    with pytest.raises(ValueError, match="n_max_trials"):
        ResamplingGuardrail(name="bad", worker=worker, guardrail=guardrail, n_max_trials=0)


async def test_input_stochastic_resampler_augments_worker_but_assesses_original() -> None:
    worker = RecordingWorker(("stale:dish", "novel:dish"))
    assessor = RecordingAssessor()
    resampler = InputStochasticResampler(
        name="stochastic_r",
        worker=worker,
        assessor=assessor,
        augmenter=lambda text, trial: f"{text}#subset-{trial}",
        n_max_trials=3,
        input_summarizer=lambda augmented: f"summary({augmented})",
    )

    result = await resampler.run("base-profile")

    assert result.output == "novel:dish"
    assert result.attempts_used == 2
    assert worker.received_inputs == ["base-profile#subset-1", "base-profile#subset-2"]
    # Assessor must always receive the ORIGINAL unaugmented input_data.
    assert [pair.input_data for pair in assessor.pairs] == ["base-profile", "base-profile"]
    assert [t.input_summary for t in result.trial_outcomes] == [
        "summary(base-profile#subset-1)",
        "summary(base-profile#subset-2)",
    ]


async def test_input_stochastic_resampler_exhaustion_and_validation() -> None:
    worker = RecordingWorker(("stale:1", "stale:2"))
    assessor = RecordingAssessor()
    resampler = InputStochasticResampler(
        name="stochastic_fail",
        worker=worker,
        assessor=assessor,
        augmenter=lambda text, trial: f"{text}-{trial}",
        n_max_trials=2,
    )

    with pytest.raises(ResamplingFailureError) as exc_info:
        await resampler.run("base")

    assert exc_info.value.attempts_used == 2
    assert len(exc_info.value.trial_outcomes) == 2

    with pytest.raises(ValueError, match="n_max_trials"):
        InputStochasticResampler(
            name="bad",
            worker=worker,
            assessor=assessor,
            augmenter=lambda text, trial: text,
            n_max_trials=0,
        )


def test_pantry_subset_augmenter_is_stateless_and_seed_deterministic() -> None:
    profile = DietaryProfile(
        user_id="user-seed-test",
        min_kcal=1800,
        max_kcal=2000,
        min_protein_g=120,
        max_net_carbs_g=50,
        pantry_ingredients=(
            "chicken",
            "salmon",
            "turkey",
            "eggs",
            "spinach",
            "broccoli",
            "fennel",
            "dill",
            "olive oil",
        ),
        preferred_cuisines=("Mediterranean", "Nordic", "Japanese"),
    )
    augmenter_a = PantrySubsetAugmenter(subset_size=4, seed=101)
    augmenter_b = PantrySubsetAugmenter(subset_size=4, seed=101)

    t1_first = augmenter_a(profile, 1)
    t2 = augmenter_a(profile, 2)
    t1_repeat = augmenter_a(profile, 1)
    t1_other_instance = augmenter_b(profile, 1)

    assert len(t1_first.pantry_ingredients) == 4
    assert t1_first == t1_repeat
    assert t1_first == t1_other_instance
    assert t1_first.pantry_ingredients != t2.pantry_ingredients
    assert t1_first.preferred_cuisines == ("Mediterranean", "Nordic", "Japanese")
    assert t2.preferred_cuisines == ("Nordic", "Japanese", "Mediterranean")

    with pytest.raises(ValueError, match="subset_size"):
        PantrySubsetAugmenter(subset_size=0)
