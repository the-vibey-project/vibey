# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract `scripts/check_root_docs_links.py` implements. Interfaces declare; they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class RootDocsLinkCheckerInterface(Protocol):
    """Reads the two front pages of the repository and says what is wrong with their links."""

    def relative_links(self, text: str) -> Sequence[str]:
        """Every link target in `text` that is neither absolute, a mail link nor an in-page anchor."""
        ...

    def absolutize(self, text: str) -> str:
        """`text` with every relative link made an absolute URL on the repository's own forge."""
        ...

    def problems(self) -> Sequence[str]:
        """One line per fault: a relative link in README.md, or a front page that omits the canon."""
        ...
