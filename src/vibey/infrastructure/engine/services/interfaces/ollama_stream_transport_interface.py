# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for one schema-constrained exchange with a local model.

Mirrors `vibey/infrastructure/engines/ollama_chat.py` (ADR-0016). Interfaces declare;
they never consume.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class OllamaStreamTransportInterface(Protocol):
    """Sends one JSON body to one URL and yields each JSON line of the streamed reply."""

    def stream_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> AsyncGenerator[dict[str, object], None]:
        """Yields objects as they arrive. `timeout` is how long one read may wait, not the
        whole answer. Raises ValueError for a non-HTTP(S) URL or a line that is not a JSON
        object."""
        ...
