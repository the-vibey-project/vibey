# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.corpus_source import CorpusSource
    from vibey.domain.engine.models.corpus_terms import CorpusTerms


@runtime_checkable
class CorpusCatalogueInterface(Protocol):
    def terms(self, source: CorpusSource) -> CorpusTerms: ...
