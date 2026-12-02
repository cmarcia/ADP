"""Unit tests for the core Voter Element, parallel dispatch, and Shannon entropy math."""

import asyncio
import math
import time

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.voter import (
    Voter,
    compute_shannon_entropy,
    reconcile_majority_votes,
)


class ConcurrencyTrackingWorker(Element[str, str]):
    """Async test worker tracking in-flight concurrency and received inputs."""

    def __init__(self, delay_seconds: float = 0.0) -> None:
        super().__init__(name="concurrency_tracking_worker")
        self._delay_seconds = delay_seconds
        self.received_inputs: list[str] = []
        self.in_flight: int = 0
        self.max_in_flight: int = 0

    async def run(self, input_data: str) -> str:
        self.received_inputs.append(input_data)
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            if self._delay_seconds > 0.0:
                await asyncio.sleep(self._delay_seconds)
            return input_data
        finally:
            self.in_flight -= 1


def test_voter_rejects_non_positive_n_votes() -> None:
    worker = ConcurrencyTrackingWorker()
    with pytest.raises(ValueError, match="n_votes must be >= 1"):
        Voter(
            name="invalid_voter",
            worker=worker,
            reconcile=lambda votes: votes,
            n_votes=0,
        )


async def test_voter_executes_all_votes_in_parallel() -> None:
    worker = ConcurrencyTrackingWorker(delay_seconds=0.05)
    voter = Voter(
        name="parallel_voter",
        worker=worker,
        reconcile=lambda votes: reconcile_majority_votes(
            votes,
            label_extractor=lambda item: item,
        ),
        n_votes=5,
    )

    start = time.perf_counter()
    result = await voter.run("critical")
    elapsed = time.perf_counter() - start

    assert worker.max_in_flight == 5
    assert elapsed < 0.18
    assert result.total_votes == 5
    assert result.winning_label == "critical"
    assert result.is_unanimous is True
    assert result.shannon_entropy_bits == 0.0
    assert result.normalized_entropy == 0.0


async def test_voter_passes_vote_index_to_perturbation() -> None:
    worker = ConcurrencyTrackingWorker()
    seen_indices: list[int] = []

    def perturb(payload: str, vote_index: int) -> str:
        seen_indices.append(vote_index)
        return f"{payload}-{vote_index}"

    voter = Voter(
        name="perturbed_voter",
        worker=worker,
        reconcile=lambda votes: tuple(votes),
        n_votes=4,
        perturbation=perturb,
    )

    votes = await voter.run("alert")

    assert seen_indices == [0, 1, 2, 3]
    assert votes == ("alert-0", "alert-1", "alert-2", "alert-3")
    assert worker.received_inputs == ["alert-0", "alert-1", "alert-2", "alert-3"]


def test_compute_shannon_entropy_exact_values() -> None:
    # Unanimous: H = 0.0
    assert compute_shannon_entropy([5]) == 0.0
    assert compute_shannon_entropy([5, 0, 0]) == 0.0

    # 4-1 split: H = -(0.8 * log2(0.8) + 0.2 * log2(0.2))
    expected_4_1 = -(0.8 * math.log2(0.8) + 0.2 * math.log2(0.2))
    assert compute_shannon_entropy([4, 1]) == pytest.approx(expected_4_1, abs=1e-9)
    assert compute_shannon_entropy([4, 1]) == pytest.approx(0.721928, abs=1e-5)

    # 2-2-1 split: H = -(2 * 0.4 * log2(0.4) + 0.2 * log2(0.2))
    expected_2_2_1 = -(2 * 0.4 * math.log2(0.4) + 0.2 * math.log2(0.2))
    assert compute_shannon_entropy([2, 2, 1]) == pytest.approx(expected_2_2_1, abs=1e-9)
    assert compute_shannon_entropy([2, 2, 1]) == pytest.approx(1.521928, abs=1e-5)

    # Uniform 5-way split: H = log2(5)
    assert compute_shannon_entropy([1, 1, 1, 1, 1]) == pytest.approx(math.log2(5), abs=1e-9)

    with pytest.raises(ValueError, match="non-negative"):
        compute_shannon_entropy([3, -1])


def test_reconcile_majority_votes_tie_breaking_and_escalation_threshold() -> None:
    # Deterministic lexicographical tie-breaking regardless of arrival order
    tied_a = reconcile_majority_votes(
        ["high", "critical", "high", "critical"],
        label_extractor=lambda item: item,
        escalate_entropy_threshold=0.65,
    )
    tied_b = reconcile_majority_votes(
        ["critical", "high", "critical", "high"],
        label_extractor=lambda item: item,
        escalate_entropy_threshold=0.65,
    )
    assert tied_a.winning_label == "critical"
    assert tied_b.winning_label == "critical"
    assert tied_a.agreement_ratio == pytest.approx(0.5)
    assert tied_a.shannon_entropy_bits == pytest.approx(1.0)
    assert tied_a.normalized_entropy == pytest.approx(0.5)
    assert tied_a.requires_escalation is False

    # Uniform 5-way split reaches normalized_entropy == 1.0 and triggers escalation
    uniform_5 = reconcile_majority_votes(
        ["a", "b", "c", "d", "e"],
        label_extractor=lambda item: item,
        escalate_entropy_threshold=0.65,
    )
    assert uniform_5.shannon_entropy_bits == pytest.approx(math.log2(5), abs=1e-9)
    assert uniform_5.normalized_entropy == pytest.approx(1.0, abs=1e-9)
    assert uniform_5.requires_escalation is True

    # Single-vote edge case has normalized_entropy == 0.0
    single = reconcile_majority_votes(
        ["low"],
        label_extractor=lambda item: item,
        escalate_entropy_threshold=0.65,
    )
    assert single.normalized_entropy == 0.0
    assert single.is_unanimous is True
    assert single.requires_escalation is False
