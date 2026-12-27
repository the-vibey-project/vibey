# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.services.interfaces.hybrid_turn_multiplexer_interface import (
    HybridTurnMultiplexerInterface,
)


class HybridTurnMultiplexer(HybridTurnMultiplexerInterface):
    """Multiplexes several lane turns through one resident server in-process.

    The semaphore is shared by dispatchers for the same endpoint/model, so independently
    constructed lane runners still share the configured model capacity. It is deliberately
    local: RabbitMQ remains the explicit cross-process mode.
    """

    _pools: dict[tuple[str, str], asyncio.Semaphore] = {}

    def __init__(self, *, concurrency: int = 2) -> None:
        if concurrency <= 0:
            raise ValueError("hybrid concurrency must be positive")
        self._concurrency = concurrency

    def dispatch(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        messages: Sequence[ChatMessage],
    ) -> AsyncIterator[ChatChunk]:
        return self._dispatch(server, info, messages)

    async def _dispatch(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        messages: Sequence[ChatMessage],
    ) -> AsyncIterator[ChatChunk]:
        key = (info.endpoint, info.model)
        pool = self._pools.setdefault(key, asyncio.Semaphore(self._concurrency))
        async with pool:
            async for chunk in server.chat_stream(info, messages):
                yield chunk
