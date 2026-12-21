# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.models_report import ModelsReport


@runtime_checkable
class ModelsCommandInterface(Protocol):
    def run(self, *, as_json: bool) -> None: ...

    def report(self) -> ModelsReport:
        """The report `run` prints."""
        ...

    def default_tag(self) -> str:
        """The tag the local loop runs here, after the person's overrides (ADR-0099)."""
        ...
