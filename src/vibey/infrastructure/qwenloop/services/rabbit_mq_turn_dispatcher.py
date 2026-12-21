# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Sequence
from typing import Any

import aio_pika

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.services.interfaces.rabbit_mq_turn_dispatcher_interface import (
    RabbitMqTurnDispatcherInterface,
)


class RabbitMqTurnDispatcher(RabbitMqTurnDispatcherInterface):
    """Request/reply dispatcher for a shared model service.

    Each request gets a correlation id and a private reply queue. The broker worker owns
    the model slot; lane processes only publish turns and consume their own ordered reply.
    """

    def __init__(
        self,
        url: str,
        *,
        request_queue: str = "vibey.llm.turns",
        connection_factory: Any = aio_pika.connect_robust,
    ) -> None:
        self._url = url
        self._request_queue = request_queue
        self._connection_factory = connection_factory

    async def dispatch_all(
        self,
        info: ServerInfo,
        messages: Sequence[ChatMessage],
    ) -> list[ChatChunk]:
        connection = await self._connection_factory(self._url)
        try:
            channel = await connection.channel()
            requests = await channel.declare_queue(self._request_queue, durable=True)
            replies = await channel.declare_queue(exclusive=True, auto_delete=True)
            correlation_id = str(uuid.uuid4())
            payload = {
                "correlation_id": correlation_id,
                "reply_to": replies.name,
                "server": {"endpoint": info.endpoint, "model": info.model, "token": info.token},
                "messages": [self._message(item) for item in messages],
            }
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(payload).encode(),
                    correlation_id=correlation_id,
                    reply_to=replies.name,
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                ),
                routing_key=requests.name,
            )
            chunks: list[ChatChunk] = []
            async with replies.iterator() as iterator:
                async for message in iterator:
                    if message.correlation_id != correlation_id:
                        continue
                    async with message.process():
                        body = json.loads(message.body)
                        if body.get("error"):
                            raise RuntimeError(str(body["error"]))
                        if "chunk" in body:
                            chunks.append(ChatChunk(**body["chunk"]))
                        if body.get("done"):
                            break
            return chunks
        finally:
            await connection.close()

    async def dispatch(
        self,
        server: InferenceServerInterface,
        info: ServerInfo,
        messages: Sequence[ChatMessage],
    ) -> AsyncIterator[ChatChunk]:
        del server  # The shared service owns the inference server.
        for chunk in await self.dispatch_all(info, messages):
            yield chunk

    @staticmethod
    def _message(message: ChatMessage) -> dict[str, object]:
        return {
            "role": message.role,
            "content": message.content,
            "tool_calls": list(message.tool_calls),
            "tool_call_id": message.tool_call_id,
        }
