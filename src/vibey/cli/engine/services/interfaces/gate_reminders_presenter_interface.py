# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind `vibey gates --remind` and `vibey doctor`'s gate-notices line.

Mirrors `vibey/cli/gate_notices.py` (ADR-0016). Interfaces declare; they never consume. The
types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.gate_reminder_report import GateReminderReport


@runtime_checkable
class GateRemindersPresenterInterface(Protocol):
    """Renders one reminder sweep: for a person first, a program second."""

    def lines(self, report: GateReminderReport) -> list[str]: ...

    def json(self, report: GateReminderReport) -> str: ...
