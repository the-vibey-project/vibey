# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.paper_provenance_interface import (
    PaperProvenanceInterface,
)


@dataclass(frozen=True)
class Provenance(PaperProvenanceInterface):
    """The article's own statement of origin, computed by the caller and never typed."""

    author: str
    email: str = ""
    affiliation: str = ""
    author_url: str = ""
    site_url: str = ""
    repository_url: str = ""
    revision: str = ""
    committed_at: str = ""
    committed_unix: int = 0
    rendered_at: str = ""
    rendered_unix: int = 0
