# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#612: one schema-constrained chat turn for `loop ask`, and the runner's `ask`."""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.cli.qwenloop.services.qwenloop_composition import QwenloopComposition
from vibey.infrastructure.qwenloop.services.interfaces.schema_chat_interface import (
    SchemaChatInterface,
)
from vibey.infrastructure.qwenloop.services.schema_chat import SchemaChat


class Opener:
    def __init__(self, body: Any) -> None:
        self.body = body
        self.sent: list[tuple[str, dict[str, Any], int]] = []

    def __call__(self, request: Any, *, timeout: int) -> io.BytesIO:
        self.sent.append((request.full_url, json.loads(request.data), timeout))
        return io.BytesIO(json.dumps(self.body).encode())


def ask(chat: SchemaChatInterface, **over: Any) -> dict[str, Any]:
    given: dict[str, Any] = {
        "endpoint": "http://h:1/v1/",
        "model": "m",
        "system": "s",
        "user": "u",
        "schema": {"type": "object"},
        "num_ctx": 4096,
        "num_predict": 100,
        "think": "low",
        "timeout": 9,
    }
    given.update(over)
    return chat.ask(**given)


def test_the_request_refuses_truncation_and_asks_the_native_api() -> None:
    opener = Opener({"message": {"content": "{}", "thinking": "x" * 5000}})
    chat = SchemaChat(opener=opener)
    assert isinstance(chat, SchemaChatInterface)

    reply = ask(chat)

    [(url, payload, timeout)] = opener.sent
    assert (url, timeout) == ("http://h:1/api/chat", 9)
    assert (payload["truncate"], payload["shift"], payload["stream"]) == (False, False, False)
    assert payload["options"] == {"temperature": 0, "num_ctx": 4096, "num_predict": 100}
    assert (payload["think"], payload["format"]) == ("low", {"type": "object"})
    assert len(reply["message"]["thinking"]) == SchemaChat.THINKING_CHARS


def test_an_unbounded_unthinking_request_says_neither() -> None:
    opener = Opener({"message": {"content": "{}"}})
    ask(SchemaChat(opener=opener), num_predict=None, think="")
    payload = opener.sent[0][1]
    assert "think" not in payload and "num_predict" not in payload["options"]


def test_a_reply_that_is_not_an_object_is_refused() -> None:
    with pytest.raises(ValueError, match="got list"):
        ask(SchemaChat(opener=Opener([])))


class Chat:
    def __init__(self, outcome: dict[str, Any] | Exception) -> None:
        self.outcome = outcome
        self.asked: list[dict[str, Any]] = []

    def ask(self, **given: Any) -> dict[str, Any]:
        self.asked.append(given)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def run(tmp_path: Path, chat: Chat) -> Any:
    for name, text in (("system.txt", "s"), ("user.txt", "u"), ("schema.json", "{}")):
        (tmp_path / name).write_text(text, encoding="utf-8")
    return CliRunner().invoke(
        QwenloopApp.app,
        [
            "ask",
            "--system-file",
            str(tmp_path / "system.txt"),
            "--user-file",
            str(tmp_path / "user.txt"),
            "--schema-file",
            str(tmp_path / "schema.json"),
            "--num-ctx",
            "4096",
            "--base-url",
            "http://h:1/v1",
            "--model",
            "m",
        ],
        obj=QwenloopComposition(schema_chat=lambda: chat),
    )


def test_the_runner_prints_the_servers_reply(tmp_path: Path) -> None:
    chat = Chat({"done_reason": "stop"})
    result = run(tmp_path, chat)
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"done_reason": "stop"}
    assert (chat.asked[0]["model"], chat.asked[0]["system"]) == ("m", "s")


def test_a_server_refusal_exits_65_with_its_reason(tmp_path: Path) -> None:
    error = urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b"too long"))  # type: ignore[arg-type]
    result = run(tmp_path, Chat(error))
    assert result.exit_code == 65
    assert "HTTP 400: too long" in result.stderr


@pytest.mark.parametrize("error", [OSError("refused"), ValueError("not json")])
def test_no_answer_exits_1(tmp_path: Path, error: Exception) -> None:
    result = run(tmp_path, Chat(error))
    assert result.exit_code == 1
    assert "gave no answer" in result.stderr
