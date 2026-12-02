"""Abstract base class for all Agent Flow Diagram processing elements."""

from abc import ABC, abstractmethod


class Element[InputT, OutputT](ABC):
    """Universal async processing node accepting InputT and producing OutputT."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    async def run(self, input_data: InputT) -> OutputT:
        """Execute this element asynchronously on input_data."""
