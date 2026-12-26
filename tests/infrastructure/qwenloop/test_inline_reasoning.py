# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An inline <think> block is reasoning, never answer or tool call (#897)."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.services.reasoning_splitter import ReasoningSplitter
from vibey.infrastructure.qwenloop.controllers.llama_cpp_server import LlamaCppServer


@pytest.mark.parametrize(
    ("content", "answer", "thought"),
    [
        ("plain  ", "plain  ", None),
        ("<think>hmm</think>\n\nyes", "yes", "hmm"),
        ("  <think>never closed", "", "never closed"),
        ("opened in the prompt</think>yes", "yes", "opened in the prompt"),
        ("write <think>x</think> to the file", "write <think>x</think> to the file", None),
        ("<think></think>yes", "yes", None),
    ],
)
def test_only_a_leading_or_orphaned_block_is_split_off(
    content: str, answer: str, thought: str | None
) -> None:
    assert ReasoningSplitter().split(content) == (answer, thought)


async def test_a_tool_call_the_model_only_thought_about_never_runs() -> None:
    reply = {
        "choices": [
            {
                "message": {
                    "reasoning": "from the field",
                    "content": '<think>{"name": "bash", "arguments": {}}</think>done',
                }
            }
        ]
    }

    def opener(*_args: Any, **_kwargs: Any) -> io.BytesIO:
        return io.BytesIO(json.dumps(reply).encode())

    server = LlamaCppServer()
    server.opener = opener
    info = ServerInfo(server.backend, "p", "http://127.0.0.1:1", owned=False, healthy=True)
    chunks = [c async for c in server.chat_stream(info, [ChatMessage("user", "go")])]

    assert [c.tool_call for c in chunks] == [None]
    assert chunks[0].text == "done"
    assert chunks[0].reasoning == 'from the field\n\n{"name": "bash", "arguments": {}}'
