# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Streaming the local model's reply, so an operator can watch it arrive (the wire log)."""

import json
import threading
import time
import urllib.request
from collections.abc import AsyncGenerator, Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.fakes.engines import RecordingModelTurns
from vibey.infrastructure.engine.services.interfaces.ollama_stream_transport_interface import (
    OllamaStreamTransportInterface,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport
from vibey.infrastructure.engine.services.wire_log import WireLog

Line = dict[str, object]


class RecordingWireLog:
    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def request(self, call: str, attempt: int, url: str, payload: Mapping[str, object]) -> None:
        self.events.append(("request", call, attempt, dict(payload)))

    def chunk(self, call: str, attempt: int, *, content: str, thinking: str) -> None:
        self.events.append(("chunk", call, attempt, content, thinking))

    def response(
        self, call: str, attempt: int, body: Mapping[str, object], elapsed_seconds: float
    ) -> None:
        assert elapsed_seconds >= 0
        self.events.append(("response", call, attempt, dict(body)))

    def error(self, call: str, attempt: int, error: BaseException, elapsed_seconds: float) -> None:
        self.events.append(("error", call, attempt, type(error).__name__, str(error)))

    def kinds(self) -> list[str]:
        return [str(event[0]) for event in self.events]


class FakeStream:
    """Plays one scripted run of lines per request."""

    def __init__(self, *runs: list[Line]) -> None:
        self.runs = list(runs)
        self.calls: list[tuple[str, dict[str, object], int]] = []

    async def stream_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> AsyncGenerator[Line, None]:
        self.calls.append((url, dict(payload), timeout))
        for line in self.runs.pop(0):
            yield line


class ForbiddenTransport:
    async def post_json(self, *args: object, **kwargs: object) -> dict[str, object]:
        raise AssertionError("a streamed run must not make a blocking request")


def _done(**fields: object) -> Line:
    return {"message": {"role": "assistant", "content": ""}, "done": True, **fields}


def _client(stream: FakeStream, log: RecordingWireLog) -> OllamaChatClient:
    return OllamaChatClient(transport=ForbiddenTransport(), stream_transport=stream, wire_log=log)


async def test_a_streamed_reply_is_put_back_together_and_every_step_is_logged() -> None:
    stream = FakeStream(
        [
            {"message": {"content": "", "thinking": "hm "}, "done": False},
            {"message": {"content": '{"a": '}},
            {"message": {"content": "1}"}},
            _done(done_reason="stop", eval_count=5, prompt_eval_count=9),
        ]
    )
    log = RecordingWireLog()

    answer = await _client(stream, log).ask("sys", "user", "json")

    assert answer == {"a": 1}
    assert stream.calls[0][1]["stream"] is True
    assert log.kinds() == ["request", "chunk", "chunk", "chunk", "response"]
    assert log.events[1][3:] == ("", "hm ")
    assert log.events[2][3:] == ('{"a": ', "")
    call_ids = {event[1] for event in log.events}
    assert len(call_ids) == 1
    body = log.events[-1][3]
    assert body["eval_count"] == 5
    assert body["message"] == {"role": "assistant", "content": '{"a": 1}', "thinking": "hm "}


async def test_a_run_nobody_is_watching_keeps_its_one_blocking_request() -> None:
    class Blocking:
        def __init__(self) -> None:
            self.payloads: list[dict[str, object]] = []

        async def post_json(
            self, url: str, payload: Mapping[str, object], *, timeout: int
        ) -> dict[str, object]:
            self.payloads.append(dict(payload))
            return {"message": {"content": '{"ok": true}'}}

    class NeverStreams:
        def stream_json(self, *args: object, **kwargs: object) -> None:
            raise AssertionError("no wire log, no streaming")

    blocking = Blocking()
    client = OllamaChatClient(transport=blocking, stream_transport=NeverStreams())  # type: ignore[arg-type]
    assert await client.ask("s", "u", "json") == {"ok": True}
    assert blocking.payloads[0]["stream"] is False


async def test_an_error_line_in_the_stream_fails_the_call_and_is_logged() -> None:
    stream = FakeStream([{"message": {"content": "par"}}, {"error": "model crashed"}])
    log = RecordingWireLog()

    with pytest.raises(ValueError, match="Ollama stream error: model crashed"):
        await _client(stream, log).ask("s", "u", "json")

    assert log.kinds() == ["request", "chunk", "error"]
    assert log.events[-1][3:] == ("ValueError", "Ollama stream error: model crashed")


async def test_a_stream_that_ends_before_done_is_a_failure_not_a_short_answer() -> None:
    log = RecordingWireLog()
    with pytest.raises(ValueError, match="ended before the answer was complete"):
        await _client(FakeStream([{"message": {"content": '{"a": 1}'}}]), log).ask("s", "u", "json")
    assert log.kinds()[-1] == "error"


async def test_odd_lines_add_nothing_and_an_empty_stream_takes_the_json_retry() -> None:
    odd = [{"message": "flat"}, {"message": {"content": 7, "thinking": None}}, _done()]
    log = RecordingWireLog()

    with pytest.raises(ValueError, match="empty message content"):
        await _client(FakeStream(odd, odd), log).ask("s", "u", {"type": "object"})

    assert log.kinds() == ["request", "response", "request", "response"]
    assert {event[2] for event in log.events} == {1, 2}
    assert len({event[1] for event in log.events}) == 1
    assert log.events[2][3]["format"] == "json"


async def test_the_budget_retry_is_a_second_attempt_of_the_same_call() -> None:
    cut_short = [
        {"message": {"content": "", "thinking": "reasoning " * 3}},
        _done(done_reason="length", prompt_eval_count=100),
    ]
    answered = [{"message": {"content": '{"ok": true}'}}, _done(done_reason="stop")]
    stream = FakeStream(cut_short, answered)
    log = RecordingWireLog()

    assert await _client(stream, log).ask("s", "u", "json") == {"ok": True}

    requests = [event for event in log.events if event[0] == "request"]
    assert [event[2] for event in requests] == [1, 2]
    assert len({event[1] for event in requests}) == 1
    assert requests[1][3]["think"] == "low"
    assert requests[1][3]["stream"] is True


async def test_the_environment_turns_streaming_on_with_a_wire_log_path(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "wire.jsonl"
    stream = FakeStream([{"message": {"content": '{"a": 1}'}}, _done()])
    client = OllamaChatClient.from_environment(
        {WireLog.WIRE_LOG_ENV: str(path)}, stream_transport=stream
    )

    assert await client.ask("s", "u", "json") == {"a": 1}

    kinds = [json.loads(line)["kind"] for line in path.read_text().splitlines()]
    assert kinds[0] == "request" and kinds[-1] == "response"
    assert stream.calls[0][1]["stream"] is True


@pytest.mark.parametrize(
    "declared", [{}, {WireLog.WIRE_LOG_ENV: ""}, {WireLog.WIRE_LOG_ENV: "   "}]
)
async def test_without_a_wire_log_path_the_environment_changes_nothing(
    declared: dict[str, str],
) -> None:
    class Blocking:
        async def post_json(
            self, url: str, payload: Mapping[str, object], *, timeout: int
        ) -> dict[str, object]:
            assert payload["stream"] is False
            return {"message": {"content": '{"a": 1}'}}

    client = OllamaChatClient.from_environment(declared, transport=Blocking())
    assert await client.ask("s", "u", "json") == {"a": 1}


async def test_a_given_wire_log_beats_the_environment(tmp_path: Path) -> None:
    log = RecordingWireLog()
    stream = FakeStream([{"message": {"content": '{"a": 1}'}}, _done()])
    client = OllamaChatClient.from_environment(
        {WireLog.WIRE_LOG_ENV: str(tmp_path / "ignored.jsonl")},
        stream_transport=stream,
        wire_log=log,
    )
    await client.ask("s", "u", "json")
    assert log.kinds()[0] == "request"
    assert not (tmp_path / "ignored.jsonl").exists()


class _Response:
    def __init__(self, lines: Any) -> None:
        self._lines = lines

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def __iter__(self) -> Any:
        return iter(self._lines)


async def test_the_real_transport_yields_each_line_as_it_arrives() -> None:
    seen: list[tuple[urllib.request.Request, int]] = []

    def opener(request: urllib.request.Request, timeout: int) -> _Response:
        seen.append((request, timeout))
        return _Response([b'{"n": 1}\n', b"\n", b'  {"n": 2}  \n'])

    transport: OllamaStreamTransportInterface = UrllibOllamaTransport(opener=opener)
    lines = [line async for line in transport.stream_json("http://h/api/chat", {"q": 1}, timeout=7)]

    assert lines == [{"n": 1}, {"n": 2}]
    ((request, timeout),) = seen
    assert timeout == 7
    assert json.loads(request.data) == {"q": 1}  # type: ignore[arg-type]


async def test_the_real_transport_refuses_what_is_not_http() -> None:
    transport = UrllibOllamaTransport(opener=lambda *a, **k: _Response([]))
    with pytest.raises(ValueError, match="non-HTTP"):
        _ = [line async for line in transport.stream_json("file:///etc/passwd", {}, timeout=1)]


async def test_the_real_transport_refuses_a_line_that_is_not_an_object() -> None:
    transport = UrllibOllamaTransport(opener=lambda *a, **k: _Response([b"[1]\n"]))
    with pytest.raises(ValueError, match="non-object line"):
        _ = [line async for line in transport.stream_json("http://h/x", {}, timeout=1)]


async def test_a_failure_to_connect_reaches_the_caller_not_the_thread() -> None:
    def opener(*args: object, **kwargs: object) -> _Response:
        raise ConnectionRefusedError("nothing listens")

    transport = UrllibOllamaTransport(opener=opener)
    with pytest.raises(ConnectionRefusedError, match="nothing listens"):
        _ = [line async for line in transport.stream_json("http://h/x", {}, timeout=1)]


async def test_closing_early_stops_the_reader_thread_without_hanging() -> None:
    def slow() -> Any:
        yield b'{"n": 1}\n'
        time.sleep(0.3)
        yield b'{"n": 2}\n'
        yield b'{"n": 3}\n'

    transport = UrllibOllamaTransport(opener=lambda *a, **k: _Response(slow()))
    stream = transport.stream_json("http://h/x", {}, timeout=1)
    assert await stream.__anext__() == {"n": 1}
    await stream.aclose()


class _Blocking(_Response):
    """A model thinking silently: the read blocks until the connection is closed."""

    def __init__(self) -> None:
        self.released = threading.Event()
        self.closed = False

    def __iter__(self) -> Any:
        yield b'{"n": 1}\n'
        self.released.wait(10)

    def close(self) -> None:
        self.closed = True
        self.released.set()


async def test_stopping_closes_the_connection_instead_of_waiting_out_the_read() -> None:
    response = _Blocking()
    transport = UrllibOllamaTransport(opener=lambda *a, **k: response)
    stream = transport.stream_json("http://h/x", {}, timeout=900)

    assert await stream.__anext__() == {"n": 1}
    started = time.monotonic()
    await stream.aclose()

    assert response.closed
    assert time.monotonic() - started < 2


def test_aborting_shuts_the_socket_down_before_closing() -> None:
    calls: list[str] = []
    sock = SimpleNamespace(shutdown=lambda how: calls.append("shutdown"))
    response = SimpleNamespace(
        fp=SimpleNamespace(raw=SimpleNamespace(_sock=sock)), close=lambda: calls.append("close")
    )

    OllamaChat._abort(response)

    assert calls == ["shutdown", "close"]


def test_aborting_survives_a_socket_and_a_response_that_will_not_close() -> None:
    calls: list[str] = []

    def refusing(name: str) -> Any:
        def refuse(*_: object) -> None:
            calls.append(name)
            raise OSError("already closed")

        return refuse

    assert (
        OllamaChat._abort(
            SimpleNamespace(
                fp=SimpleNamespace(
                    raw=SimpleNamespace(_sock=SimpleNamespace(shutdown=refusing("shutdown")))
                ),
                close=refusing("close"),
            )
        )
        is None
    )
    assert calls == ["shutdown", "close"]  # close is still attempted after shutdown fails
    calls.clear()
    assert OllamaChat._abort(SimpleNamespace(close=refusing("close"))) is None
    assert calls == ["close"]


def test_a_stop_that_came_while_connecting_reads_nothing() -> None:
    class _Unread(_Response):
        def __iter__(self) -> Any:
            raise AssertionError("must not read after a stop")

    stop = threading.Event()
    stop.set()
    opened: list[Any] = []
    transport = UrllibOllamaTransport(opener=lambda *a, **k: _Unread([]))

    assert list(transport._read_lines("http://h/x", {}, 1, stop, opened)) == []
    assert len(opened) == 1


def test_a_stop_between_lines_ends_the_read_without_the_next_line() -> None:
    stop = threading.Event()
    transport = UrllibOllamaTransport(
        opener=lambda *a, **k: _Response([b'{"n": 1}\n', b'{"n": 2}\n'])
    )
    reading = transport._read_lines("http://h/x", {}, 1, stop, [])

    assert next(reading) == {"n": 1}
    stop.set()
    assert next(reading, None) is None


async def test_a_streamed_exchange_reports_the_final_lines_usage() -> None:
    stream = FakeStream([{"message": {"content": "{}"}}, _done(eval_count=5, prompt_eval_count=9)])
    turns = RecordingModelTurns()
    client = OllamaChatClient(
        transport=ForbiddenTransport(),
        stream_transport=stream,
        wire_log=RecordingWireLog(),
        turns=turns,
    )

    await client.ask("s", "u", "json")

    (end,) = turns.ends
    assert (end.input_tokens, end.output_tokens) == (9, 5)
