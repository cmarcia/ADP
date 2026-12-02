"""Unit tests for CommitteeVoter and DivergentCommitteeVoter variants."""

import statistics

import pytest

from adp_patterns.core import Element
from adp_patterns.patterns.voter import (
    CommitteeVoter,
    DivergentCommitteeVoter,
    RiskScoreVote,
    SpecialistFinding,
    aggregate_divergent_findings,
    reconcile_committee_scores,
)


class FixedOutputElement[OutputT](Element[str, OutputT]):
    """Minimal test Element returning a fixed typed payload."""

    def __init__(self, name: str, output: OutputT) -> None:
        super().__init__(name=name)
        self._output = output

    async def run(self, input_data: str) -> OutputT:
        return self._output


def test_committee_and_divergent_voters_reject_empty_panels() -> None:
    with pytest.raises(ValueError, match="members must be non-empty"):
        CommitteeVoter(
            name="empty_committee",
            members=(),
            reconcile=reconcile_committee_scores,
        )

    with pytest.raises(ValueError, match="specialists must be non-empty"):
        DivergentCommitteeVoter(
            name="empty_divergent",
            specialists=(),
            aggregate=aggregate_divergent_findings,
        )


async def test_committee_voter_computes_exact_statistics_and_disagreement_flags() -> None:
    tight_judges = (
        FixedOutputElement(
            "j1",
            RiskScoreVote(
                judge_name="network",
                domain="network_forensics",
                risk_score=94,
                confidence_notes="DNS C2",
                primary_signal="beaconing",
            ),
        ),
        FixedOutputElement(
            "j2",
            RiskScoreVote(
                judge_name="identity",
                domain="identity_access",
                risk_score=89,
                confidence_notes="STS dump",
                primary_signal="iam_dump",
            ),
        ),
        FixedOutputElement(
            "j3",
            RiskScoreVote(
                judge_name="runtime",
                domain="cloud_runtime",
                risk_score=92,
                confidence_notes="Rootkit",
                primary_signal="kmod",
            ),
        ),
    )

    tight_committee = CommitteeVoter(
        name="tight_committee",
        members=tight_judges,
        reconcile=lambda votes: reconcile_committee_scores(votes, high_disagreement_spread=20),
    )
    tight_result = await tight_committee.run("alert-891")

    assert tight_result.mean_score == pytest.approx(statistics.fmean([94, 89, 92]))
    assert tight_result.median_score == 92.0
    assert tight_result.min_score == 89
    assert tight_result.max_score == 94
    assert tight_result.std_dev == pytest.approx(statistics.pstdev([94, 89, 92]))
    assert tight_result.score_spread == 5
    assert tight_result.high_disagreement is False

    wide_judges = (
        FixedOutputElement(
            "j1",
            RiskScoreVote(
                judge_name="network",
                domain="network_forensics",
                risk_score=38,
                confidence_notes="Normal TLS",
                primary_signal="tls",
            ),
        ),
        FixedOutputElement(
            "j2",
            RiskScoreVote(
                judge_name="identity",
                domain="identity_access",
                risk_score=84,
                confidence_notes="Off-hours burst",
                primary_signal="burst",
            ),
        ),
        FixedOutputElement(
            "j3",
            RiskScoreVote(
                judge_name="runtime",
                domain="cloud_runtime",
                risk_score=61,
                confidence_notes="High memory",
                primary_signal="mem",
            ),
        ),
    )

    wide_committee = CommitteeVoter(
        name="wide_committee",
        members=wide_judges,
        reconcile=lambda votes: reconcile_committee_scores(votes, high_disagreement_spread=20),
    )
    wide_result = await wide_committee.run("alert-904")

    assert wide_result.mean_score == pytest.approx(61.0)
    assert wide_result.median_score == 61.0
    assert wide_result.min_score == 38
    assert wide_result.max_score == 84
    assert wide_result.std_dev == pytest.approx(statistics.pstdev([38, 84, 61]))
    assert wide_result.score_spread == 46
    assert wide_result.high_disagreement is True


async def test_divergent_committee_preserves_unique_compliance_flags_and_deduplicates() -> None:
    specialists = (
        FixedOutputElement(
            "attack_hunter",
            SpecialistFinding(
                specialist_name="attack_vector_hunter",
                domain="attack_vector",
                summary="C2 persistence detected.",
                critical_flags=("Active C2 Beacon",),
                recommended_actions=(
                    "Block C2 domain at firewall",
                    "Capture memory dump",
                ),
            ),
        ),
        FixedOutputElement(
            "blast_assessor",
            SpecialistFinding(
                specialist_name="blast_radius_assessor",
                domain="blast_radius",
                summary="Billing DB affected.",
                critical_flags=("Tier-0 Billing Cluster Exposed",),
                recommended_actions=(
                    "block c2 domain at firewall",
                    "Promote standby replica",
                ),
            ),
        ),
        FixedOutputElement(
            "compliance",
            SpecialistFinding(
                specialist_name="compliance_notifier",
                domain="regulatory_compliance",
                summary="EU personal data exfiltration triggers statutory notice.",
                critical_flags=("GDPR Article 33 72-Hour Breach Notification Clock Started",),
                recommended_actions=("Notify Data Protection Officer within 2 hours",),
            ),
        ),
    )

    divergent = DivergentCommitteeVoter(
        name="divergent_panel",
        specialists=specialists,
        aggregate=aggregate_divergent_findings,
    )
    report = await divergent.run("alert-891")

    assert report.specialist_domains == (
        "attack_vector",
        "blast_radius",
        "regulatory_compliance",
    )
    # Single-specialist GDPR compliance flag is preserved without being outvoted.
    assert report.all_critical_flags == (
        "Active C2 Beacon",
        "Tier-0 Billing Cluster Exposed",
        "GDPR Article 33 72-Hour Breach Notification Clock Started",
    )
    # Case-insensitive deduplication preserves first-seen casing and order.
    assert report.consolidated_actions == (
        "Block C2 domain at firewall",
        "Capture memory dump",
        "Promote standby replica",
        "Notify Data Protection Officer within 2 hours",
    )
