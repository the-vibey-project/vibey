# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CorpusArticle:
    """One article read from a dump, as plain text with its provenance."""

    article_id: str
    revision_id: str
    revision_date: str
    title: str
    url: str
    text: str
