# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.test_outcome import TestOutcome


@runtime_checkable
class TestOutcomePolicyInterface(Protocol):
    """Turns a pytest exit code into an outcome."""

    def classify(
        self, exit_code: int | None, *, timed_out: bool, gate_failures: int
    ) -> TestOutcome: ...
