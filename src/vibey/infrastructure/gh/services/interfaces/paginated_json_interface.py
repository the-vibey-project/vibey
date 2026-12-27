# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PaginatedJsonInterface(Protocol):
    """Reads what `gh api --paginate` prints."""

    @staticmethod
    def decode(text: str) -> list[dict[str, Any]]:
        """Every object in the output, which is one merged JSON array on current releases of
        the client and concatenated arrays (`[...][...]`) on older ones; decoding value by
        value reads both."""
        ...
