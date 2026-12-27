# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.interfaces.flag_answer_interface import FlagAnswerInterface


class FlagAnswer(FlagAnswerInterface):
    """Answered by one flag and nothing after it: the interview's `--defaults`."""

    def __init__(self, flag: str) -> None:
        self._flag = flag

    def arguments(self, gate: HumanGateRecord) -> tuple[str, ...]:
        return (self._flag,)

    def fill_in(self, gate: HumanGateRecord) -> str | None:
        return None
