# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.setup_report import SetupReport


@runtime_checkable
class ContributorSetupInterface(Protocol):
    """One idempotent entry point from `git clone` to hooks installed and a database to test on."""

    def run(self, *, postgres: bool = ..., doctor: bool = ...) -> SetupReport:
        """Do each step, and report only what was observed afterwards."""
        ...

    def check(self) -> SetupReport:
        """Report the same state without changing or running anything."""
        ...

    def render(self, report: SetupReport) -> list[str]:
        """The report as lines for a terminal."""
        ...
