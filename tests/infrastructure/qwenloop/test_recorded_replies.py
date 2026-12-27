# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a real gpt-oss:20b sends is split into its answer and its reasoning (#897)."""

from __future__ import annotations

import io
import json
from typing import Any

from tests.infrastructure.qwenloop.recorded_replies import (
    OLLAMA_V1_GPT_OSS_ANSWER,
    OLLAMA_V1_GPT_OSS_TOOL_CALL,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer


async def _chunks(reply: dict[str, Any]) -> list[ChatChunk]:
    def opener(*_args: Any, **_kwargs: Any) -> io.BytesIO:
        return io.BytesIO(json.dumps(reply).encode())

    server = LlamaCppServer()
    server.opener = opener
    info = ServerInfo(server.backend, "p", "http://127.0.0.1:1", owned=False, healthy=True)
    return [c async for c in server.chat_stream(info, [ChatMessage("user", "go")])]


async def test_the_recorded_answer_keeps_its_reasoning_out_of_the_answer() -> None:
    message = OLLAMA_V1_GPT_OSS_ANSWER["choices"][0]["message"]

    (chunk,) = await _chunks(OLLAMA_V1_GPT_OSS_ANSWER)

    assert chunk.text == message["content"] == "ready"
    assert chunk.reasoning == message["reasoning"]
    assert chunk.tool_call is None


async def test_the_recorded_tool_call_runs_and_its_reasoning_is_only_logged() -> None:
    message = OLLAMA_V1_GPT_OSS_TOOL_CALL["choices"][0]["message"]

    call, last = await _chunks(OLLAMA_V1_GPT_OSS_TOOL_CALL)

    assert call.tool_call == {
        "name": "read_file",
        "arguments": {"path": "README.md"},
        "id": message["tool_calls"][0]["id"],
    }
    assert last.text == ""
    assert last.reasoning == message["reasoning"]
