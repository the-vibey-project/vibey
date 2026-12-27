# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.repositories.interfaces.sqlite_corpus_index_interface import (
    SqliteCorpusIndexInterface,
)


@runtime_checkable
class CorpusLocationInterface(Protocol):
    def index(self, declared: str) -> SqliteCorpusIndexInterface: ...
