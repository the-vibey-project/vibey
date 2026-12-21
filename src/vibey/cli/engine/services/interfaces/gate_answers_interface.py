# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateAnswers` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.answer_rule_interface import AnswerRuleInterface
    from vibey.cli.engine.services.interfaces.flag_answer_interface import FlagAnswerInterface
    from vibey.cli.engine.services.interfaces.gate_answer_commands_interface import (
        GateAnswerCommandsInterface,
    )
    from vibey.cli.engine.services.interfaces.option_answer_interface import OptionAnswerInterface
    from vibey.cli.engine.services.interfaces.raw_answer_interface import RawAnswerInterface


@runtime_checkable
class GateAnswersInterface(Protocol):
    @classmethod
    def free_form(cls) -> RawAnswerInterface: ...

    @classmethod
    def defaults(cls) -> FlagAnswerInterface: ...

    @classmethod
    def verdict(cls) -> OptionAnswerInterface: ...

    @classmethod
    def choice(cls) -> OptionAnswerInterface: ...

    @classmethod
    def any_answer(cls) -> RawAnswerInterface: ...

    @classmethod
    def answer_rules(cls) -> MappingProxyType[str, AnswerRuleInterface]: ...

    @classmethod
    def gate_answers(cls) -> GateAnswerCommandsInterface: ...
