# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the sovereign VISUAL_DESIGN producer.

The runtime seam the visual handler consumes is `VisualInventoryProducerInterface` in
`application/engine/services/interfaces/`; this declares it again beside the class,
with the strict decoder the class is judged by. Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GptossloopVisualProviderInterface(Protocol):
    @property
    def max_attempts(self) -> int:
        """How many model answers `inventory` judges before it gives up."""
        ...

    def decode(self, data: Mapping[str, object]) -> Any:
        """A complete `VisualInventory`, or ValueError naming the first rule the answer breaks."""
        ...

    async def inventory(self, events: Sequence[Any]) -> Any:
        """A complete inventory within `max_attempts` answers, or ModelAnswerRejected."""
        ...
