# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.codexloop.models.continue_model import ContinueModel
from vibey.domain.codexloop.models.done import Done
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.codexloop_completion import CodexloopCompletion
from vibey.domain.codexloop.services.interfaces.completion_evaluator_interface import (
    CompletionEvaluatorInterface,
)


class CompletionEvaluator(CompletionEvaluatorInterface):
    """Map turn signals + capacity into a completion verdict.

    Capacity rejection always outranks a completion claim. Within an
    ``Available`` turn the layers are: structured output, then a done-marker
    line in the final message, then ``Continue``.
    """

    def __init__(self, done_marker: str = CodexloopCompletion.DEFAULT_DONE_MARKER) -> None:
        self._done_marker = done_marker

    def evaluate(
        self, signals: TurnSignals, capacity: CodexloopCapacity.CapacityState
    ) -> CodexloopCompletion.CompletionVerdict:
        parsed = CodexloopCompletion._parse_structured(signals.structured_output)

        if not CodexloopCompletion._is_available(capacity):
            return ContinueModel(remaining=CodexloopCompletion._remaining_from(parsed))

        if parsed is not None:
            structured = CodexloopCompletion._verdict_from_structured(parsed)
            if structured is not None:
                return structured

        if CodexloopCompletion._marker_on_own_line(signals.final_message, self._done_marker):
            return Done()

        return ContinueModel(remaining=[])
