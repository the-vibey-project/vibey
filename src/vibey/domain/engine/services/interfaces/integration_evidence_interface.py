# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class IntegrationEvidenceInterface(Protocol):
    """A cycle's integration gate evidence: the latest record per work item."""

    @property
    def unmeasured(self) -> tuple[str, ...]:
        """The work items whose integration ran no verification command."""
        ...

    @property
    def measured(self) -> bool:
        """True only when there is a record and every item ran at least one gate."""
        ...

    def statement(self) -> str:
        """One plain sentence for the reviewer and for a gate prompt."""
        ...

    def junit_xml(self) -> str:
        """A JUnit report of exactly what ran."""
        ...

    def coverage_json(self) -> str:
        """Coverage is not measured by vibey, so it is never claimed."""
        ...
