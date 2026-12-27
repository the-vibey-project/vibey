# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PhaseResult` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PhaseResultInterface[T](Protocol):
    @staticmethod
    def run_phase(
        name: str,
        fn: Callable[..., T],
        *args: Any,
        namespace: str = ...,
        alert_severity: str | None = ...,
        aggregate_counter: str | None = ...,
        **kwargs: Any,
    ) -> PhaseResultInterface[T]:
        """Run ``fn`` under a try/except. NEVER re-raises."""
        ...

    @staticmethod
    def run_phases(
        phases: list[tuple[str, Callable[..., Any]]],
        *,
        namespace: str = ...,
        alert_severity: str | None = ...,
    ) -> Sequence[PhaseResultInterface[Any]]:
        """Run a list of (name, callable) pairs in order, swallowing per-phase failures so subsequent phases still execute."""
        ...
