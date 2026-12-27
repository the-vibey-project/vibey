# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerPublication` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.search_tokenizer_interface import (
        SearchTokenizerInterface,
    )


@runtime_checkable
class LedgerPublicationInterface(Protocol):
    @classmethod
    def search_tokenizer(cls) -> SearchTokenizerInterface: ...
