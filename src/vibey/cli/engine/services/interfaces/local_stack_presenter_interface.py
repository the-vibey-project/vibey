# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the local stack's report as `vibey install` prints it (#685, ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.local_stack_report import LocalStackReport


@runtime_checkable
class LocalStackPresenterInterface(Protocol):
    def lines(self, report: LocalStackReport, hints: Mapping[str, str] | None = None) -> list[str]:
        """The host, a line a dependency with its fix or next step, and a summary."""
        ...
