# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind the generated `.importlinter` (ADR-0115, ADR-0118, ADR-0044)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ImportlinterContractsInterface(Protocol):
    """Renders the import contracts the declared layout implies."""

    def render(self) -> str:
        """The whole `.importlinter` file."""
        ...

    def differing(self) -> list[str]:
        """One sentence when the file on disk is not what `render` makes; empty when it is."""
        ...
