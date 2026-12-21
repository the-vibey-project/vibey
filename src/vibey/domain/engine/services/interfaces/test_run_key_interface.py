# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.test_environment import TestEnvironment
    from vibey.domain.engine.models.test_selection import TestSelection


@runtime_checkable
class TestRunKeyInterface(Protocol):
    """What identifies a test run."""

    @staticmethod
    def canonical(
        self, tree: str, selection: TestSelection, environment: TestEnvironment
    ) -> str: ...

    @staticmethod
    def derive(self, tree: str, selection: TestSelection, environment: TestEnvironment) -> str: ...
