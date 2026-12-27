# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LocalDumpCorpus` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.corpus_interface import CorpusInterface


@runtime_checkable
class LocalDumpCorpusInterface(CorpusInterface, Protocol):
    """A `CorpusInterface` over one index file and one dump file."""
