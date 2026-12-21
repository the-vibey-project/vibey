# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.loops_report import LoopsReport


@runtime_checkable
class LoopsCommandInterface(Protocol):
    """Runs `vibey loops`, with no database and no network."""

    def run(self, *, as_json: bool) -> None: ...

    def report(self) -> LoopsReport:
        """The report `run` prints; the hub's loops route returns it too."""
        ...
