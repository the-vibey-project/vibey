# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Replay a fixed session through the loop's own chat client and time each turn (8.g).

The client attaches the coding tool schema and sets no `max_tokens`, so `qwenloop-turn-v1`
numbers include those prompt tokens and an uncapped reply. They are not comparable with the
2026-09-22 measurement, which sent no tools and capped the reply (10.f): the method string is
recorded with every result so the two are never mixed.
"""

from __future__ import annotations

from typing import Final

from vibey.application.qwenloop.services.interfaces.clock_interface import ClockInterface
from vibey.application.qwenloop.services.interfaces.inference_server_interface import (
    InferenceServerInterface,
)
from vibey.application.qwenloop.services.interfaces.model_bench_interface import (
    ModelBenchInterface,
)
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.bench_result import BenchResult
from vibey.domain.qwenloop.models.bench_script import BenchScript
from vibey.domain.qwenloop.models.bench_turn import BenchTurn
from vibey.domain.qwenloop.models.server_info import ServerInfo


class ModelBench(ModelBenchInterface):
    METHOD: Final[str] = "qwenloop-turn-v1"

    def __init__(self, *, server: InferenceServerInterface, clock: ClockInterface) -> None:
        self._server = server
        self._clock = clock

    async def run(self, info: ServerInfo, script: BenchScript, *, turns: int = 10) -> BenchResult:
        """`turns` timed turns. An error from the server propagates: a partial bench is not
        evidence."""
        if turns < 1:
            raise ValueError("turns must be at least 1")
        messages = [ChatMessage("system", script.system), ChatMessage("user", script.opening)]
        measured: list[BenchTurn] = []
        for number in range(1, turns + 1):
            reply = ""
            tool_calls = input_tokens = output_tokens = 0
            timings = None
            started = self._clock.monotonic()
            async for chunk in self._server.chat_stream(info, messages):
                if chunk.tool_call:
                    tool_calls += 1
                else:
                    reply += chunk.text
                input_tokens = chunk.input_tokens or input_tokens
                output_tokens = chunk.output_tokens or output_tokens
                if chunk.timings is not None:
                    timings = chunk.timings
            wall = self._clock.monotonic() - started
            measured.append(
                BenchTurn(number, wall, input_tokens, output_tokens, timings, tool_calls)
            )
            path, text = script.tool_results[(number - 1) % len(script.tool_results)]
            messages.append(ChatMessage("assistant", reply))
            messages.append(
                ChatMessage("user", f"Tool result (read_file {path}):\n{text}\n\nNext step?")
            )
        return BenchResult(
            info.model or info.profile, info.backend.value, self.METHOD, tuple(measured)
        )

    def summary(self, result: BenchResult) -> dict[str, object]:
        rates = [t.output_tokens / t.wall_s for t in result.turns if t.wall_s != 0]
        server = [
            t.timings["predicted_per_second"]
            for t in result.turns
            if t.timings is not None and "predicted_per_second" in t.timings
        ]
        return {
            "turns": len(result.turns),
            "total_wall_s": round(sum(t.wall_s for t in result.turns), 1),
            "input_tokens_total": sum(t.input_tokens for t in result.turns),
            "output_tokens_total": sum(t.output_tokens for t in result.turns),
            "final_ctx_tokens": result.turns[-1].input_tokens if result.turns else 0,
            "mean_output_tps": round(sum(rates) / len(rates), 1) if rates else None,
            "server_mean_gen_tps": round(sum(server) / len(server), 1) if server else None,
            "model": result.model,
            "backend": result.backend,
            "method": result.method,
        }
