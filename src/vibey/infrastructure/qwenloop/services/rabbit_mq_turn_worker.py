# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

import aio_pika

from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.services.interfaces.rabbit_mq_turn_worker_interface import (
    RabbitMqTurnWorkerInterface,
)


class RabbitMqTurnWorker(RabbitMqTurnWorkerInterface):
    """Hosts one inference server behind a durable, multi-lane turn queue."""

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

    async def serve(self, server: InferenceServerInterface, info: ServerInfo) -> None:
        connection = await self._connection_factory(self._url)
        try:
            channel = await connection.channel()
            queue = await channel.declare_queue(self._request_queue, durable=True)
            async with queue.iterator() as messages:
                async for message in messages:
                    await self._handle(channel, server, info, message)
        finally:
            await connection.close()

    async def _handle(
        self, channel: Any, server: InferenceServerInterface, info: ServerInfo, message: Any
    ) -> None:
        async with message.process():
            request = json.loads(message.body)
            reply_to = str(request["reply_to"])
            correlation_id = str(request["correlation_id"])
            try:
                stream = server.chat_stream(
                    info,
                    [
                        ChatMessage(
                            role=item["role"],
                            content=item.get("content", ""),
                            tool_calls=tuple(item.get("tool_calls", ())),
                            tool_call_id=item.get("tool_call_id"),
                        )
                        for item in request["messages"]
                    ],
                )
                async for chunk in stream:
                    await self._publish(
                        channel,
                        reply_to,
                        correlation_id,
                        {"chunk": self._chunk(chunk), "done": False},
                    )
                await self._publish(channel, reply_to, correlation_id, {"done": True})
            except Exception as exc:
                await self._publish(channel, reply_to, correlation_id, {"error": str(exc)})

    @staticmethod
    async def _publish(
        channel: Any, reply_to: str, correlation_id: str, body: dict[str, object]
    ) -> None:
        await channel.default_exchange.publish(
            aio_pika.Message(
                body=json.dumps(body).encode(),
                correlation_id=correlation_id,
            ),
            routing_key=reply_to,
        )

    @staticmethod
    def _chunk(chunk: ChatChunk) -> dict[str, object]:
        return {
            "text": chunk.text,
            "tool_call": chunk.tool_call,
            "input_tokens": chunk.input_tokens,
            "output_tokens": chunk.output_tokens,
            "timings": chunk.timings,
            "finish_reason": chunk.finish_reason,
        }
