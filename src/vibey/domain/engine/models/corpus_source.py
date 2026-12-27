# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from enum import StrEnum


class CorpusSource(StrEnum):
    """An encyclopaedia a local corpus may be asked to hold."""

    WIKIPEDIA = "wikipedia"
    GROKIPEDIA = "grokipedia"
