# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PaperProvenanceInterface(Protocol):
    """What a submitted article states about itself: who wrote it, from which revision, when.

    Every field is a fact the renderer places in the byline, the first-page note and the
    provenance paragraph; none is invented by the renderer. Empty strings are omitted.
    """

    author: str
    email: str
    affiliation: str
    author_url: str
    site_url: str
    repository_url: str
    revision: str
    committed_at: str
    committed_unix: int
    rendered_at: str
    rendered_unix: int
