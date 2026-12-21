# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Protocol definitions for Local Stack installation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dependency_report import DependencyReport


@runtime_checkable
class DependencyInstallerInterface(Protocol):
    key: str

    def check(self) -> DependencyReport: ...

    def install(self) -> DependencyReport: ...
