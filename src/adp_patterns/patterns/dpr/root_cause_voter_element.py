"""RootCauseVoterElement casting a structured RootCauseVote per TelemetryFragment."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.models import RootCauseVote, TelemetryFragment

_SYSTEM_INSTRUCTION = (
    "You are an SRE incident classifier voting on the primary root-cause domain based strictly "
    "on a single telemetry fragment. Select the single best RootCauseDomain enum value supported "
    "by the evidence in this fragment and cite concrete supporting telemetry."
)


def _build_vote_prompt(fragment: TelemetryFragment) -> str:
    return (
        "Classify the primary RootCauseDomain evidenced by this telemetry fragment "
        "and return a structured RootCauseVote.\n"
        f"Fragment ID: {fragment.fragment_id}\n"
        f"Modality: {fragment.modality.value}\n"
        f"Window: {fragment.window_label}\n\n"
        f"{fragment.to_text()}"
    )


class RootCauseVoterElement(IntelligentElement[TelemetryFragment, RootCauseVote]):
    """Per-fragment voter element used inside DecomposeVoter."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "root_cause_voter",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_SYSTEM_INSTRUCTION,
            prompt_builder=_build_vote_prompt,
            response_schema=RootCauseVote,
            task_tag="dpr_root_cause_vote",
            temperature=temperature,
        )
