"""PostmortemRecomposerElement synthesizing fragment findings with fragmentation concealment."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.models import FragmentFinding, PostmortemSynthesis

_SYSTEM_INSTRUCTION = (
    "You are a Principal SRE writing an executive postmortem from structured telemetry findings. "
    "Deduplicate overlapping observations, align all events chronologically in UTC, distinguish "
    "primary root cause from downstream symptoms, and enforce strict fragmentation concealment: "
    "never mention chunks, slices, fragments, or window labels in your final narrative."
)


def _build_recompose_prompt(findings: list[FragmentFinding]) -> str:
    sections: list[str] = [
        f"Synthesize the following {len(findings)} structured findings into a single "
        "seamless PostmortemSynthesis with zero references to underlying fragmentation.\n"
    ]
    for finding in findings:
        anomalies = "; ".join(finding.anomalies) or "none"
        highlights = "; ".join(finding.timeline_highlights) or "none"
        services = ", ".join(finding.suspected_services) or "none"
        sections.append(
            f"[{finding.fragment_id}] modality={finding.modality.value} "
            f"window={finding.window_label} confidence={finding.confidence:.2f}\n"
            f"  Suspected Services : {services}\n"
            f"  Anomalies          : {anomalies}\n"
            f"  Timeline Highlights: {highlights}\n"
            f"  Hypothesis         : {finding.root_cause_hypothesis}"
        )
    return "\n\n".join(sections)


class PostmortemRecomposerElement(
    IntelligentElement[list[FragmentFinding], PostmortemSynthesis]
):
    """Stage 3 DPR recomposer folding N FragmentFindings into one cohesive PostmortemSynthesis."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "postmortem_recomposer",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_SYSTEM_INSTRUCTION,
            prompt_builder=_build_recompose_prompt,
            response_schema=PostmortemSynthesis,
            task_tag="dpr_postmortem_recompose",
            temperature=temperature,
        )
