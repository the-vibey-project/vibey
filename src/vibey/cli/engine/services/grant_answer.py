# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.gate_answers import GateAnswers
from vibey.cli.engine.services.interfaces.grant_answer_interface import GrantAnswerInterface


class GrantAnswer(GrantAnswerInterface):
    """Answered by `--raw` naming a new bound under the key the gate's handler reads,
    `{"max_rounds": N}`; the person puts the number where the placeholder is."""

    def __init__(self, key: str, *, placeholder: str = GateAnswers.GRANT_PLACEHOLDER) -> None:
        self._key = key
        self._placeholder = placeholder

    def arguments(self, gate: HumanGateRecord) -> tuple[str, ...]:
        return ("--raw", f"{{{json.dumps(self._key)}: {self._placeholder}}}")

    def fill_in(self, gate: HumanGateRecord) -> str | None:
        return f"{self._placeholder} with the new {self._key}"
