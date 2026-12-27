# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface
from vibey.cli.engine.services.interfaces.option_answer_interface import OptionAnswerInterface


class OptionAnswer(OptionAnswerInterface):
    """Answered by `--verdict` or `--choice` with one of the gate's own options: its
    declared default, else its first. A gate offering neither is answered the way
    `fallback` is -- this never names a value the gate did not offer."""

    def __init__(self, flag: str, *, fallback: AnswerRuleInterface) -> None:
        self._flag = flag
        self._fallback = fallback

    def arguments(self, gate: HumanGateRecord) -> tuple[str, ...]:
        value = self._suggested(gate)
        if value is None:
            return self._fallback.arguments(gate)
        return (self._flag, value)

    def fill_in(self, gate: HumanGateRecord) -> str | None:
        if self._suggested(gate) is None:
            return self._fallback.fill_in(gate)
        return None

    @staticmethod
    def _suggested(gate: HumanGateRecord) -> str | None:
        if gate.default_answer:
            return gate.default_answer
        return gate.options[0] if gate.options else None
