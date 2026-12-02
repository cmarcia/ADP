"""Sequential composition pipeline for decorator-style EditingErrand passes."""

from collections.abc import Sequence

from adp_patterns.core import Element
from adp_patterns.patterns.errand.editing_errand import EditingErrand


class EditingPipeline(Element[str, str]):
    """Chains one or more EditingErrand instances sequentially over a text draft."""

    def __init__(
        self,
        name: str,
        editors: Sequence[EditingErrand],
    ) -> None:
        super().__init__(name=name)
        if not editors:
            raise ValueError("EditingPipeline requires at least one EditingErrand.")
        self._editors: tuple[EditingErrand, ...] = tuple(editors)

    async def run(self, input_data: str) -> str:
        """Pass text sequentially through every configured EditingErrand."""
        current = input_data
        for editor in self._editors:
            current = await editor.run(current)
        return current
