# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.corpus_packet import CorpusPacket


@runtime_checkable
class CorpusPacketSourceInterface(Protocol):
    async def packet(self, query: str, *, max_passages: int, budget_chars: int) -> CorpusPacket:
        """The cited passages the local corpus holds for `query`. Never uses the network."""
        ...
