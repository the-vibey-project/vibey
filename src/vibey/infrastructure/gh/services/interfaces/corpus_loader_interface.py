# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.built_case import BuiltCase
    from vibey.infrastructure.gh.models.canary_case import CanaryCase
    from vibey.infrastructure.gh.models.corpus import Corpus


@runtime_checkable
class CorpusLoaderInterface(Protocol):
    """Reads, validates and builds the corpus."""

    def load(self, path: Path) -> Corpus:
        """The corpus at `path`, or `ValueError` naming every way it is malformed."""
        ...

    def build(self, corpus: Corpus, case: CanaryCase) -> BuiltCase:
        """The file at the pin, every edit applied, the diff, and a defect's lines.
        `ValueError` when the file cannot be read or an edit does not apply exactly once."""
        ...

    def problems(
        self, corpus: Corpus, *, min_defects: int, min_classes: int, min_controls: int
    ) -> list[str]:
        """Every reason the corpus is not a measurement: too few defects, classes or
        controls, or a case that does not build. Empty when it is one."""
        ...

    def diff(self, path: str, before: str, after: str) -> str:
        """A git-style unified diff of one file, three lines of context."""
        ...
