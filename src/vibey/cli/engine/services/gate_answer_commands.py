# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import shlex
from collections.abc import Mapping

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface
from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
    GateAnswerCommandsInterface,
)


class GateAnswerCommands(GateAnswerCommandsInterface):
    """Renders `answer_with`: the `vibey answer` command for one gate, by the rule for its
    kind, every word quoted for the shell."""

    def __init__(
        self,
        rules: Mapping[str, AnswerRuleInterface] | None = None,
        *,
        fallback: AnswerRuleInterface | None = None,
        program: tuple[str, ...] = ("vibey", "answer"),
    ) -> None:
        from vibey.cli.engine.services.gate_answers import GateAnswers

        if rules is None:
            rules = GateAnswers.answer_rules()
        if fallback is None:
            fallback = GateAnswers.free_form()
        self._rules = rules
        self._fallback = fallback
        self._program = program

    def rule(self, kind: str) -> AnswerRuleInterface:
        return self._rules.get(kind, self._fallback)

    def command(self, gate: HumanGateRecord) -> str:
        return shlex.join(
            (*self._program, str(gate.gate_id), *self.rule(gate.kind).arguments(gate))
        )
