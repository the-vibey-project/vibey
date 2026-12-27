# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TypedDict


class CorpusIndex(TypedDict):
    """The published index: the chained corpus hash, its documents, and every chunk."""

    corpus_sha256: str
    documents: list[str]
    chunks: list[dict[str, object]]
