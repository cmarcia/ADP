"""RemediationRecomposerElement merging per-runbook extracts into one RemediationPlan."""

from adp_patterns.core.intelligent_element import IntelligentElement
from adp_patterns.core.llm_client import LLMClient
from adp_patterns.patterns.dpr.models import RemediationPlan, RunbookActionExtract

_SYSTEM_INSTRUCTION = (
    "You are a Principal SRE synthesizing extracted guidance from multiple operational runbooks "
    "into a single deduplicated, prioritized RemediationPlan. Preserve all cited runbook IDs and "
    "ensure immediate actions, preventive actions, and rollback triggers are crisp and actionable."
)


def _build_remediation_prompt(extracts: list[RunbookActionExtract]) -> str:
    blocks: list[str] = [
        f"Merge the following {len(extracts)} runbook extracts into one unified RemediationPlan.\n"
    ]
    for extract in extracts:
        blocks.append(
            f"[{extract.doc_id}] {extract.runbook_title}\n"
            f"  Symptoms           : {'; '.join(extract.matching_symptoms) or 'none'}\n"
            f"  Immediate Actions  : {'; '.join(extract.immediate_mitigations) or 'none'}\n"
            f"  Preventive Actions : {'; '.join(extract.preventive_actions) or 'none'}\n"
            f"  Rollback Triggers  : {'; '.join(extract.rollback_triggers) or 'none'}"
        )
    return "\n\n".join(blocks)


class RemediationRecomposerElement(
    IntelligentElement[list[RunbookActionExtract], RemediationPlan]
):
    """Stage 3 recomposer for RetrieverProcessRecompose producing a unified RemediationPlan."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        name: str = "remediation_recomposer",
        temperature: float = 0.0,
    ) -> None:
        super().__init__(
            name=name,
            llm_client=llm_client,
            system_instruction=_SYSTEM_INSTRUCTION,
            prompt_builder=_build_remediation_prompt,
            response_schema=RemediationPlan,
            task_tag="dpr_remediation_recompose",
            temperature=temperature,
        )
