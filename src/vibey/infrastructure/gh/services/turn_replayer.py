# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.services.answer_shape import AnswerShape
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.turn_replayer_interface import (
    TurnReplayerInterface,
)
from vibey.infrastructure.gh.services.turn_outcome import TurnOutcome


class TurnReplayer(TurnReplayerInterface):
    """Replays segments with `workers` closed-loop workers: each takes the next segment and
    sends its turns in order, so a worker keeps its own prefix warm exactly as one lane
    does, and N workers are N lanes contending for the runner."""

    def __init__(
        self,
        client: OllamaClientInterface,
        model: str,
        *,
        num_ctx: int,
        num_predict: int = 768,
        seed: int = 42,
        temperature: float = 0.0,
        keep_alive: str = "30m",
        timeout_s: float = 900.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._model = model
        self._num_ctx = num_ctx
        self._num_predict = num_predict
        self._seed = seed
        self._temperature = temperature
        self._keep_alive = keep_alive
        self._timeout_s = timeout_s
        self._clock = clock

    def body(
        self, messages: Sequence[Any], tools: Sequence[Any], num_predict: int
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": list(messages),
            "stream": False,
            # Refuse, never silently cut: Ollama otherwise drops the FRONT of an oversized
            # prompt to about half the window and answers as if nothing happened.
            "truncate": False,
            "shift": False,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": self._temperature,
                "seed": self._seed,
                "num_ctx": self._num_ctx,
                "num_predict": num_predict,
            },
        }
        if tools:
            body["tools"] = list(tools)
        return body

    def warm(self) -> TurnOutcome:
        """Load the model at this context before anything is timed."""
        turn = {"id": "warm", "messages": [{"role": "user", "content": "Reply: ready"}]}
        return self._turn(-1, {"turns": [turn]}, turn, 0, 0.0, first=True, num_predict=8)

    def run(self, segments: Sequence[Any], workers: int) -> list[TurnOutcome]:
        work: queue.SimpleQueue[tuple[int, Any]] = queue.SimpleQueue()
        for index, segment in enumerate(segments):
            work.put((index, segment))
        results: list[TurnOutcome] = []
        lock = threading.Lock()
        origin = self._clock()

        def worker(number: int) -> None:
            while True:
                try:
                    index, segment = work.get_nowait()
                except queue.Empty:
                    return
                for position, turn in enumerate(segment["turns"]):
                    outcome = self._turn(index, segment, turn, number, origin, first=position == 0)
                    with lock:
                        results.append(outcome)

        threads = [threading.Thread(target=worker, args=(n,), daemon=True) for n in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return sorted(results, key=lambda outcome: (outcome.started_s, outcome.turn_id))

    def _turn(
        self,
        index: int,
        segment: Mapping[str, Any],
        turn: Mapping[str, Any],
        worker: int,
        origin: float,
        *,
        first: bool,
        num_predict: int | None = None,
    ) -> TurnOutcome:
        body = self.body(
            turn["messages"], segment.get("tools") or [], num_predict or self._num_predict
        )
        started = self._clock() - origin
        status, data = self._client.chat(body, self._timeout_s)
        ended = self._clock() - origin
        error = "" if status == 200 else str(data.get("error", "") or f"status {status}")
        if not error and not data.get("done_reason"):
            # Measured, not supposed: Ollama answers HTTP 200 with no done_reason and no
            # output when llama-server's decode fails underneath it (a Metal command buffer
            # out of memory, say). A status is not an answer; this is a failed turn.
            error = "the runner answered 200 without finishing (no done_reason): a silent failure"
        structure, exact = AnswerShape.of(data.get("message") or {}) if not error else ("", "")
        return TurnOutcome(
            segment=index,
            turn_id=str(turn.get("id", "")),
            worker=worker,
            started_s=round(started, 3),
            ended_s=round(ended, 3),
            status=status,
            error=error[:300],
            done_reason=str(data.get("done_reason", "")),
            prompt_tokens=int(data.get("prompt_eval_count", 0) or 0),
            output_tokens=int(data.get("eval_count", 0) or 0),
            prompt_ms=round(int(data.get("prompt_eval_duration", 0) or 0) / 1e6, 1),
            output_ms=round(int(data.get("eval_duration", 0) or 0) / 1e6, 1),
            recorded_input_tokens=int(turn.get("recorded_input_tokens", 0) or 0),
            first_in_segment=first,
            signature=structure,
            exact=exact,
        )
