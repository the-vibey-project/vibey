# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
    from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface


@runtime_checkable
class GateAnswerCommandsInterface(Protocol):
    """Renders the exact `vibey answer` command for a gate, by the gate's kind."""

    def rule(self, kind: str) -> AnswerRuleInterface:
        """The rule for `kind`; the free-form fallback for a kind with none."""
        ...

    def command(self, gate: HumanGateRecord) -> str:
        """One line a shell runs as printed: every word quoted as the shell needs it."""
        ...
