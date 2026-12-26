# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the sovereign chat port and its recorder (#520)."""

import re
from collections.abc import Mapping, Sequence

from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer


class InMemorySovereignChat:
    """Answers from a script, and keeps what it was asked."""

    def __init__(
        self,
        answers: Sequence[Mapping[str, object]],
        *,
        loop_id: str = "sovereignloop",
        engine_id: str = "gptossloop",
        model: str = "gpt-oss:20b",
    ) -> None:
        self._answers = list(answers)
        self._loop_id = loop_id
        self._engine_id = engine_id
        self._model = model
        self.requests: list[PinnedChatRequest] = []

    async def ask(self, request: PinnedChatRequest) -> RoutedChatAnswer:
        self.requests.append(request)
        if not self._answers:
            raise LookupError("no scripted sovereign answer left")
        value = self._answers.pop(0)
        if not isinstance(value, dict):
            raise ValueError(f"expected a JSON object, got {type(value).__name__}")
        model = request.model_pin or self._model
        return RoutedChatAnswer(
            value=value,
            loop_id=self._loop_id,
            engine_id=self._engine_id,
            seat=re.sub(r"[^a-z0-9-]", "-", model.lower()),
            model=model,
            run_id=f"fake-run-{len(self.requests)}",
        )


class InMemoryRoutedChatRecorder:
    def __init__(self) -> None:
        self.records: list[tuple[PinnedChatRequest, RoutedChatAnswer]] = []

    async def record(self, request: PinnedChatRequest, answer: RoutedChatAnswer) -> None:
        self.records.append((request, answer))
