"""Unit tests for the core Resampler pattern invariants and error handling."""

from collections.abc import Sequence

import pytest

from adp_patterns.core import Element, IntelligentElement, MockLLMClient, MockRule
from adp_patterns.patterns.resampler import (
    AssessmentPair,
    CriterionAssessment,
    Resampler,
    ResamplingFailureError,
)


class SequenceWorker(Element[str, str]):
    """Test worker returning predefined outputs while recording every received input."""

    def __init__(self, outputs: Sequence[str]) -> None:
        super().__init__(name="sequence_worker")
        self._outputs = tuple(outputs)
        self.received_inputs: list[str] = []

    async def run(self, input_data: str) -> str:
        self.received_inputs.append(input_data)
        index = min(len(self.received_inputs) - 1, len(self._outputs) - 1)
        return self._outputs[index]


class TargetValueAssessor(Element[AssessmentPair[str, str], CriterionAssessment]):
    """Test assessor passing only when output_data equals expected_value."""

    def __init__(self, expected_value: str) -> None:
        super().__init__(name="target_value_assessor")
        self._expected_value = expected_value
        self.received_pairs: list[AssessmentPair[str, str]] = []

    async def run(
        self,
        input_data: AssessmentPair[str, str],
    ) -> CriterionAssessment:
        self.received_pairs.append(input_data)
        if input_data.output_data == self._expected_value:
            return CriterionAssessment(passed=True, reason="Matched expected output.")
        return CriterionAssessment(
            passed=False,
            failed_criteria=("value_mismatch",),
            reason=f"Got {input_data.output_data!r}, expected {self._expected_value!r}.",
        )


async def test_resampler_succeeds_on_first_trial_without_extra_calls() -> None:
    worker = SequenceWorker(("valid", "unused"))
    assessor = TargetValueAssessor("valid")
    resampler = Resampler(name="r1", worker=worker, assessor=assessor, n_max_trials=4)

    result = await resampler.run("original-input")

    assert result.output == "valid"
    assert result.attempts_used == 1
    assert result.max_trials == 4
    assert len(result.trial_outcomes) == 1
    assert result.trial_outcomes[0].passed is True
    assert worker.received_inputs == ["original-input"]


async def test_resampler_converges_across_multiple_trials_with_zero_feedback() -> None:
    worker = SequenceWorker(("bad-1", "bad-2", "valid"))
    assessor = TargetValueAssessor("valid")
    resampler = Resampler(name="r_multi", worker=worker, assessor=assessor, n_max_trials=4)

    result = await resampler.run("immutable-input")

    assert result.output == "valid"
    assert result.attempts_used == 3
    assert [t.passed for t in result.trial_outcomes] == [False, False, True]
    assert [t.trial_number for t in result.trial_outcomes] == [1, 2, 3]
    # Strict absence of material feedback: identical input passed on every trial.
    assert worker.received_inputs == ["immutable-input", "immutable-input", "immutable-input"]


async def test_resampler_sends_byte_identical_llm_prompts_across_trials() -> None:
    client = MockLLMClient(
        rules=(
            MockRule(
                task_tag="gen",
                responses=("draft-fail-1", "draft-fail-2", "draft-pass"),
            ),
        )
    )
    worker: IntelligentElement[str, str] = IntelligentElement(
        name="ie_worker",
        llm_client=client,
        system_instruction="Produce a clean candidate.",
        prompt_builder=lambda text: f"Task payload: {text}",
        task_tag="gen",
    )
    assessor = TargetValueAssessor("draft-pass")
    resampler = Resampler(name="r_llm", worker=worker, assessor=assessor, n_max_trials=3)

    result = await resampler.run("same-payload")

    assert result.output == "draft-pass"
    assert result.attempts_used == 3
    assert len(client.calls) == 3
    assert len({call.prompt for call in client.calls}) == 1
    assert client.calls[0].prompt == "Task payload: same-payload"


async def test_resampler_raises_failure_error_with_telemetry_on_exhaustion() -> None:
    worker = SequenceWorker(("bad-1", "bad-2", "bad-3"))
    assessor = TargetValueAssessor("never-produced")
    resampler = Resampler(name="r_fail", worker=worker, assessor=assessor, n_max_trials=3)

    with pytest.raises(ResamplingFailureError) as exc_info:
        await resampler.run("strict-input")

    err = exc_info.value
    assert err.attempts_used == 3
    assert err.max_trials == 3
    assert len(err.trial_outcomes) == 3
    assert all(not outcome.passed for outcome in err.trial_outcomes)
    assert err.trial_outcomes[0].failed_criteria == ("value_mismatch",)


def test_resampler_rejects_non_positive_max_trials() -> None:
    worker = SequenceWorker(("ok",))
    assessor = TargetValueAssessor("ok")

    with pytest.raises(ValueError, match="n_max_trials"):
        Resampler(name="invalid", worker=worker, assessor=assessor, n_max_trials=0)

    with pytest.raises(ValueError, match="n_max_trials"):
        Resampler(name="invalid_neg", worker=worker, assessor=assessor, n_max_trials=-2)
