# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OptionAnswer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class OptionAnswerInterface(Protocol):
    def arguments(self, gate: HumanGateRecord) -> tuple[str, ...]: ...

    def fill_in(self, gate: HumanGateRecord) -> str | None: ...
