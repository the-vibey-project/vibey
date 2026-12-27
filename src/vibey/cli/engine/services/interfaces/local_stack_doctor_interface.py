# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of `vibey doctor`'s local-stack section (#686, ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LocalStackDoctorInterface(Protocol):
    def lines(self) -> list[str]:
        """What the local stack holds, a line a dependency. Installs nothing."""
        ...
