# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass

from vibey.domain.engine.models.corpus_source import CorpusSource


@dataclass(frozen=True, slots=True)
class CorpusTerms:
    """What a source's published terms allow, and what a quoted passage must carry."""

    source: CorpusSource
    copy_permitted: bool
    terms_url: str
    licence: str = ""
    licence_url: str = ""
    share_alike: bool = False
    contributors: str = ""
    host_suffix: str = ""
    refusal: str = ""
