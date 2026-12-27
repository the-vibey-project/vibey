# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SchemaChatInterface(Protocol):
    """One schema-constrained chat turn with no tools, answered as the server sent it."""

    def ask(
        self,
        *,
        endpoint: str,
        model: str,
        system: str,
        user: str,
        schema: Mapping[str, Any],
        num_ctx: int,
        num_predict: int | None,
        think: str,
        timeout: int,
    ) -> dict[str, Any]:
        """Ollama's `/api/chat` reply. Raises `urllib.error.HTTPError` when the server
        refuses, `OSError` when it cannot be reached and `ValueError` for a reply that is not
        a JSON object."""
        ...
