# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.run_record_interface import RunRecordInterface


@runtime_checkable
class OutcomeTableInterface(Protocol):
    """A tabulation of review records over a stated span of runs."""

    runs: Sequence[RunRecordInterface]

    def counts(self, key: str) -> dict[str, int]:
        """How many readable records carry each value of `key` (`lane`, `code`,
        `verdict`), most frequent first."""
        ...

    def sources(self) -> dict[str, int]:
        """How many runs each source answered for, every source named, zero included."""
        ...

    def as_json(self) -> dict[str, Any]:
        """The whole table, the span it covers and every run's record, for a program."""
        ...

    def render(self) -> str:
        """The table for a person: its object, its source, its span and its cutoff first."""
        ...
