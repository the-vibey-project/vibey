# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateAutoAnswer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.gate_auto_answer_report import GateAutoAnswerReport


@runtime_checkable
class GateAutoAnswerInterface(Protocol):
    @staticmethod
    def auto_answer_startup_line(policy: Any) -> str:
        """Said once at startup: exactly which gates this worker will answer, so it is never a surprise, and which it never will."""
        ...

    @staticmethod
    def auto_answer_lines(report: GateAutoAnswerReport, *, limit: int) -> list[str]:
        """One line per answer, per failure, and one when the limit is used up."""
        ...
