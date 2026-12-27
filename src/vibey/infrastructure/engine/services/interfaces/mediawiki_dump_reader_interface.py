# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.corpus_article import CorpusArticle
    from vibey.domain.engine.models.corpus_terms import CorpusTerms


@runtime_checkable
class MediawikiDumpReaderInterface(Protocol):
    def articles(self, dump: Path, terms: CorpusTerms) -> Iterator[CorpusArticle]:
        """The dump's articles: namespace 0, redirects left out."""
        ...
