# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.interfaces.raw_answer_interface import RawAnswerInterface


class RawAnswer(RawAnswerInterface):
    """Answered by `--raw` and one JSON text: a fixed answer, or a placeholder a person
    replaces -- `fill_in` says what with."""

    def __init__(self, text: str, *, fill_in: str | None = None) -> None:
        self._text = text
        self._fill_in = fill_in

    def arguments(self, gate: HumanGateRecord) -> tuple[str, ...]:
        return ("--raw", self._text)

    def fill_in(self, gate: HumanGateRecord) -> str | None:
        return self._fill_in
