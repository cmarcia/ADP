"""FragmentAnalyzerElement extracting structured findings from a single TelemetryFragment."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.models import FragmentFinding, TelemetryFragment

_SYSTEM_INSTRUCTION = (
    "You are a Staff Site Reliability Engineer analyzing a single bounded slice of "
    "production incident telemetry. Extract concrete anomalies, key UTC timeline highlights, "
    "suspected services, and a grounded root-cause hypothesis strictly from the provided events. "
    "Do not speculate beyond the evidence in this slice."
)


def _build_fragment_prompt(fragment: TelemetryFragment) -> str:
    return (
        "Analyze the following telemetry fragment and return a structured FragmentFinding.\n"
        f"Fragment ID: {fragment.fragment_id}\n"
        f"Modality: {fragment.modality.value}\n"
        f"Window: {fragment.window_label}\n"
        f"Has Overlap Prefix: {fragment.has_overlap_prefix}\n\n"
        f"{fragment.to_text()}"
    )


class FragmentAnalyzerElement(IntelligentElement[TelemetryFragment, FragmentFinding]):
    """Stage 2 DPR processor inspecting a single TelemetryFragment at full attention."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "fragment_analyzer",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_SYSTEM_INSTRUCTION,
            prompt_builder=_build_fragment_prompt,
            response_schema=FragmentFinding,
            task_tag="dpr_fragment_analysis",
            temperature=temperature,
        )
