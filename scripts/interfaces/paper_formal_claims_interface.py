# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts `scripts/paper_formal_claims.py` implements. Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol


class PaperFormalClaimsInterface(Protocol):
    """Judges every theorem and invariant block of the paper against the claim manifest."""

    def rows(self) -> Sequence[Any]:
        """One row per block, and one per manifest entry that matches no block."""
        ...

    def render(self, rows: Sequence[Any]) -> str:
        """The rows as lines of text, each with its status and the paper line it names."""
        ...

    def exit_code(self, rows: Sequence[Any]) -> int:
        """0 when every row passes and the paper has at least one block, else 1."""
        ...
