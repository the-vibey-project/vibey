# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A model bench replays one fixed session through the loop's own chat client (8.g, 10.f)."""

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime

import pytest

from vibey.application.qwenloop.services.interfaces.model_bench_interface import (
    ModelBenchInterface,
)
from vibey.application.qwenloop.services.model_bench import ModelBench
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.bench_result import BenchResult
from vibey.domain.qwenloop.models.bench_script import BenchScript
from vibey.domain.qwenloop.models.bench_turn import BenchTurn
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo

SCRIPT = BenchScript(
    system="s", opening="o", tool_results=(("a.py", "A"), ("b.py", "B"), ("c.py", "C"))
)
BACKEND = next(iter(Backend))
INFO = ServerInfo(backend=BACKEND, profile="p", endpoint="http://x", owned=False, healthy=True)


class _Server:
    """Yields the chunks planned for each call and keeps what it was sent."""

    def __init__(self, *calls: list[ChatChunk], error: Exception | None = None) -> None:
        self.calls = calls
        self.error = error
        self.received: list[list[ChatMessage]] = []

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]:
        self.received.append(list(messages))
        if self.error is not None:
            raise self.error
        planned = self.calls[(len(self.received) - 1) % len(self.calls)] if self.calls else []
        for chunk in planned:
            yield chunk


class _Clock:
    def __init__(self, *readings: float) -> None:
        self.readings = list(readings)

    def monotonic(self) -> float:
        return self.readings.pop(0)

    def now(self) -> datetime:
        return datetime(2026, 1, 1, tzinfo=UTC)


def _bench(server: _Server, *readings: float) -> ModelBench:
    return ModelBench(server=server, clock=_Clock(*readings))  # type: ignore[arg-type]


async def test_each_turn_appends_the_reply_and_the_next_tool_result_wrapping_around() -> None:
    server = _Server([ChatChunk(text="re"), ChatChunk(text="ply")])

    await _bench(server, *range(8)).run(INFO, SCRIPT, turns=4)

    assert [len(m) for m in server.received] == [2, 4, 6, 8]
    assert server.received[1][-2] == ChatMessage("assistant", "reply")
    assert server.received[1][-1] == ChatMessage(
        "user", "Tool result (read_file a.py):\nA\n\nNext step?"
    )
    assert "read_file c.py" in server.received[3][-1].content


async def test_walls_come_from_the_injected_clock() -> None:
    result = await _bench(_Server([ChatChunk(text="x")]), 0.0, 2.0, 2.0, 5.0).run(
        INFO, SCRIPT, turns=2
    )

    assert [t.wall_s for t in result.turns] == [2.0, 3.0]
    assert _bench(_Server()).summary(result)["total_wall_s"] == 5.0


async def test_the_last_non_zero_counts_and_timings_win_and_tool_calls_are_not_echoed() -> None:
    server = _Server(
        [
            ChatChunk(text="a", input_tokens=7, output_tokens=3, timings={"x": 1.0}),
            ChatChunk(text="CALL", tool_call={"name": "read_file"}),
            ChatChunk(tool_call={"name": "run"}),
            ChatChunk(),
        ]
    )

    result = await _bench(server, *range(4)).run(INFO, SCRIPT, turns=2)

    turn = result.turns[0]
    assert (turn.input_tokens, turn.output_tokens, turn.tool_calls) == (7, 3, 2)
    assert turn.timings == {"x": 1.0}
    assert server.received[1][-2].content == "a"


def _turn(n: int, wall: float, out: int, timings: dict[str, float] | None) -> BenchTurn:
    return BenchTurn(
        turn=n,
        wall_s=wall,
        input_tokens=100 * n,
        output_tokens=out,
        timings=timings,
        tool_calls=0,
    )


def test_summary_fields() -> None:
    turns = (
        _turn(1, 2.04, 10, {"predicted_per_second": 4.0}),
        _turn(2, 0.0, 99, {"other": 1.0}),
        _turn(3, 4.04, 10, {"predicted_per_second": 5.0}),
    )

    summary = _bench(_Server()).summary(
        BenchResult(model="m", backend="b", method="v", turns=turns)
    )

    assert summary == {
        "turns": 3,
        "total_wall_s": 6.1,
        "input_tokens_total": 600,
        "output_tokens_total": 119,
        "final_ctx_tokens": 300,
        "mean_output_tps": 3.7,
        "server_mean_gen_tps": 4.5,
        "model": "m",
        "backend": "b",
        "method": "v",
    }


@pytest.mark.parametrize("turns", [(), (_turn(1, 0.0, 1, None),)])
def test_a_summary_with_nothing_to_average_says_none(turns: tuple[BenchTurn, ...]) -> None:
    summary = _bench(_Server()).summary(
        BenchResult(model="m", backend="b", method="v", turns=turns)
    )

    assert summary["mean_output_tps"] is None
    assert summary["server_mean_gen_tps"] is None
    assert summary["final_ctx_tokens"] == (100 if turns else 0)


async def test_the_result_names_the_model_backend_and_method() -> None:
    result = await _bench(_Server([ChatChunk()]), 0.0, 1.0).run(INFO, SCRIPT, turns=1)

    assert (result.model, result.backend) == ("p", BACKEND.value)
    assert result.method == "qwenloop-turn-v1"


async def test_ten_turns_are_the_default() -> None:
    result = await _bench(_Server([ChatChunk()]), *range(20)).run(INFO, SCRIPT)

    assert len(result.turns) == 10


async def test_fewer_than_one_turn_is_refused_before_the_server_is_asked() -> None:
    server = _Server()

    with pytest.raises(ValueError, match="turns must be at least 1"):
        await _bench(server).run(INFO, SCRIPT, turns=0)

    assert server.received == []


def test_a_script_needs_a_tool_result() -> None:
    with pytest.raises(ValueError, match="at least one tool result"):
        BenchScript(system="s", opening="o", tool_results=())


async def test_a_server_error_propagates() -> None:
    with pytest.raises(RuntimeError, match="down"):
        await _bench(_Server(error=RuntimeError("down")), 0.0).run(INFO, SCRIPT, turns=1)


def test_the_bench_satisfies_its_interface() -> None:
    assert isinstance(_bench(_Server()), ModelBenchInterface)
