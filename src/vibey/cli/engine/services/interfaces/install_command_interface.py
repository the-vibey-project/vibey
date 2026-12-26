# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the local-stack half of `vibey install` (#685, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class InstallCommandInterface(Protocol):
    def run(
        self,
        *,
        only: tuple[str, ...] = (),
        extra: tuple[str, ...] = (),
        no_model: bool = False,
        model: str | None = None,
        yes: bool = False,
        check: bool = False,
    ) -> tuple[list[str], int]:
        """What to print, and the exit code: 0 ready, 1 not ready, 2 a name or setting vibey
        will not use."""
        ...
