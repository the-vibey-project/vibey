# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts `scripts/ledger_codec_benchmark.py` implements. Interfaces declare; they
never consume.

A *corpus reader* hands over whole project ledgers. A *codec catalog* says which codec a
name means, or why it cannot run here. A *cell meter* measures one codec at one chunk size,
and an *isolator* gives it a process of its own, so peak memory and a cold first pass mean
something. A *page* writes the record into its GENERATED block.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol


class CorpusReaderInterface(Protocol):
    """Reads ledgers to measure on."""

    def read(self) -> list[tuple[Any, ...]]:
        """One tuple of ledger events per project, each in seq order."""
        ...


class CodecCatalogInterface(Protocol):
    """Turns a codec name into a codec, or into the reason it cannot run here."""

    def codec(self, name: str) -> Any:
        """A compression codec, or a `str` saying why `name` is not measurable."""
        ...


class CellMeterInterface(Protocol):
    """Measures one codec at one chunk size over every corpus."""

    def measure(
        self,
        codec_name: str,
        window: int,
        corpora: Sequence[tuple[Any, ...]],
        runs: int,
    ) -> dict[str, Any]:
        """The cell: its figures, or `status: skipped` with the reason."""
        ...


class IsolatorInterface(Protocol):
    """Runs one cell measurement where no earlier cell can flatter or burden it."""

    def run(
        self,
        codec_name: str,
        window: int,
        corpora: Sequence[tuple[Any, ...]],
        runs: int,
    ) -> dict[str, Any]:
        """The cell the meter measured."""
        ...


class BenchmarkRecordInterface(Protocol):
    """The append-only record of runs."""

    def runs(self) -> list[dict[str, Any]]:
        """Every recorded run, oldest first. A malformed line raises."""
        ...

    def append(self, run: Mapping[str, Any]) -> None:
        """Add one run as one new line."""
        ...


class BenchmarkPageInterface(Protocol):
    """The docs page whose table is generated from the record."""

    def rendered(self, text: str, runs: Sequence[Mapping[str, Any]]) -> str:
        """`text` with the GENERATED block rewritten from `runs`."""
        ...
