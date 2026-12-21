# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Direct, hybrid, and RabbitMQ-backed model-turn dispatchers."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.services.interfaces.direct_turn_dispatcher_interface import (
    DirectTurnDispatcherInterface,
)


class DirectTurnDispatcher(DirectTurnDispatcherInterface):
    """The existing one-run-at-a-time behavior, kept as the safe default."""

    def dispatch(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        messages: Sequence[ChatMessage],
    ) -> AsyncIterator[ChatChunk]:
        return server.chat_stream(info, messages)
