# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RabbitMqTurnDispatcher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
        InferenceServerInterface,
    )
    from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
    from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
    from vibey.domain.qwenloop.models.server_info import ServerInfo


@runtime_checkable
class RabbitMqTurnDispatcherInterface(Protocol):
    async def dispatch_all(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> list[ChatChunk]: ...

    async def dispatch(
        self, server: InferenceServerInterface, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]: ...
