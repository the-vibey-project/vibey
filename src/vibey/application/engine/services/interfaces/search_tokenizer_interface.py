# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class SearchTokenizerInterface(Protocol):
    """Turns a payload into the words a client-side search matches."""

    def tokens(self, payload: Mapping[str, object]) -> tuple[str, ...]:
        """Lower-cased words from every string and number, each once, sorted."""
        ...
