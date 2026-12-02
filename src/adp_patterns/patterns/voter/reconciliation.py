"""Pure deterministic reconciliation and Shannon entropy functions for Pattern 04: Voter."""

import math
import statistics
from collections import Counter
from collections.abc import Callable, Iterable, Sequence

from adp_patterns.patterns.voter.models import (
    CommitteeScoreResult,
    DivergentFindingsReport,
    MajorityVoteResult,
    RiskScoreVote,
    SpecialistFinding,
)


def compute_shannon_entropy(counts: Sequence[int]) -> float:
    """Compute Shannon distribution entropy H = -sum(p_i * log2(p_i)) in bits."""
    if any(count < 0 for count in counts):
        raise ValueError("Vote counts must be non-negative.")

    total = sum(counts)
    if total == 0:
        return 0.0

    entropy = -sum((count / total) * math.log2(count / total) for count in counts if count > 0)
    if abs(entropy) < 1e-12:
        return 0.0
    return entropy


def reconcile_majority_votes[VoteT](
    votes: Sequence[VoteT],
    *,
    label_extractor: Callable[[VoteT], str],
    escalate_entropy_threshold: float = 0.65,
) -> MajorityVoteResult[VoteT]:
    """Reconcile categorical votes via deterministic majority tally and Shannon entropy."""
    if not votes:
        raise ValueError("votes must be non-empty.")
    if not 0.0 <= escalate_entropy_threshold <= 1.0:
        raise ValueError(
            f"escalate_entropy_threshold must be in [0.0, 1.0], got {escalate_entropy_threshold}."
        )

    labels = [label_extractor(vote) for vote in votes]
    counts = Counter(labels)
    total_votes = len(votes)

    # Deterministic tie-breaking: highest count first, then lexicographical label order.
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    winning_label, winning_count = ranked[0]
    winning_vote = next(
        vote for vote, label in zip(votes, labels, strict=True) if label == winning_label
    )

    vote_counts = dict(ranked)
    vote_distribution = {label: count / total_votes for label, count in ranked}
    agreement_ratio = winning_count / total_votes

    shannon_entropy_bits = compute_shannon_entropy(list(counts.values()))
    max_entropy = math.log2(total_votes) if total_votes > 1 else 0.0
    if max_entropy > 0.0:
        normalized_entropy = min(1.0, max(0.0, shannon_entropy_bits / max_entropy))
    else:
        normalized_entropy = 0.0

    return MajorityVoteResult[VoteT](
        winning_label=winning_label,
        winning_vote=winning_vote,
        votes=tuple(votes),
        vote_counts=vote_counts,
        vote_distribution=vote_distribution,
        total_votes=total_votes,
        agreement_ratio=agreement_ratio,
        shannon_entropy_bits=shannon_entropy_bits,
        normalized_entropy=normalized_entropy,
        is_unanimous=len(counts) == 1,
        requires_escalation=normalized_entropy >= escalate_entropy_threshold,
    )


def reconcile_committee_scores(
    votes: Sequence[RiskScoreVote],
    *,
    high_disagreement_spread: int = 20,
) -> CommitteeScoreResult:
    """Reconcile 0-100 committee risk scores into summary statistics and disagreement flags."""
    if not votes:
        raise ValueError("votes must be non-empty.")
    if high_disagreement_spread < 0:
        raise ValueError(
            f"high_disagreement_spread must be >= 0, got {high_disagreement_spread}."
        )

    scores = [vote.risk_score for vote in votes]
    min_score = min(scores)
    max_score = max(scores)
    score_spread = max_score - min_score

    return CommitteeScoreResult(
        votes=tuple(votes),
        mean_score=statistics.fmean(scores),
        median_score=float(statistics.median(scores)),
        min_score=min_score,
        max_score=max_score,
        std_dev=statistics.pstdev(scores),
        score_spread=score_spread,
        high_disagreement=score_spread >= high_disagreement_spread,
    )


def _deduplicate_preserve_order(items: Iterable[str]) -> tuple[str, ...]:
    """Return unique non-empty strings deduplicated case-insensitively in first-seen order."""
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return tuple(result)


def aggregate_divergent_findings(
    findings: Sequence[SpecialistFinding],
) -> DivergentFindingsReport:
    """Non-reductively combine divergent specialist findings while deduplicating flags/actions."""
    if not findings:
        raise ValueError("findings must be non-empty.")

    all_critical_flags = _deduplicate_preserve_order(
        flag for finding in findings for flag in finding.critical_flags
    )
    consolidated_actions = _deduplicate_preserve_order(
        action for finding in findings for action in finding.recommended_actions
    )
    specialist_domains = _deduplicate_preserve_order(finding.domain for finding in findings)

    return DivergentFindingsReport(
        findings=tuple(findings),
        all_critical_flags=all_critical_flags,
        consolidated_actions=consolidated_actions,
        specialist_domains=specialist_domains,
    )
