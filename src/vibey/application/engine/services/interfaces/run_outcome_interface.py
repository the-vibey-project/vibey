# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunOutcomeInterface(Protocol):
    complete: bool

    capacity_rejected: bool

    capacity_state: str | None

    exit_code: int | None

    diagnostic_tail: str

    def misconfiguration_gate(self, descriptor: object, work_item_id: str | None) -> object:
        """Return the repair gate for backend exit 78, or ``None``."""
        ...
