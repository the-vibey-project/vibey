# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol


class ExporterRelayInterface(Protocol):
    """Calls one hook on an optional exporter and never lets it fail the caller."""

    def call(self, hook: str, *args: object) -> None: ...
