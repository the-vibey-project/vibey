# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.review_timings import ReviewTimings


class RequestLog(RequestLogInterface):
    """Every request one review made of the model, in order (`RequestLogInterface`).

    `clock` is the seam every elapsed time is read from (`time.monotonic`, looked up when
    called, without one). `on_change` is told every entry each time one opens or closes, so
    a caller can keep a record on disk that a cancelled or killed process leaves behind
    with the request it was waiting on still named.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], float] | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
    ) -> None:
        self._clock = clock
        self._on_change = on_change
        self._began = self._now()
        self._entries: list[dict[str, Any]] = []
        self._opened: dict[int, float] = {}
        self._part = (1, 1)
        self._attempt = 0

    def _now(self) -> float:
        return (self._clock or time.monotonic)()

    def _changed(self) -> None:
        if self._on_change is not None:
            self._on_change(self.entries())

    def part(self, index: int, count: int) -> None:
        self._part = (index, count)
        self._attempt = 0

    def attempt(self) -> int:
        self._attempt += 1
        return self._attempt

    def open(self, kind: str, **fields: Any) -> int:
        now = self._now()
        index = len(self._entries)
        self._entries.append(
            {
                "kind": kind,
                "part": self._part[0],
                "of": self._part[1],
                "attempt": self._attempt,
                "at_seconds": round(now - self._began, 3),
                # Every entry carries every field, so a record written mid-request reads
                # the same way as one written after: unfinished, nothing answered yet.
                "finished": False,
                "elapsed_seconds": None,
                "code": None,
                "answered": False,
                "ollama": None,
                **fields,
            }
        )
        self._opened[index] = now
        self._changed()
        return index

    def close(self, index: int, **fields: Any) -> None:
        entry = self._entries[index]
        entry.update(fields)
        entry["finished"] = True
        entry["elapsed_seconds"] = round(self._now() - self._opened.pop(index), 3)
        self._changed()

    def entries(self) -> list[dict[str, Any]]:
        return [dict(entry) for entry in self._entries]

    @staticmethod
    def _number(value: object) -> float | None:
        """`value` as a finite, non-negative number, or None: a malformed counter is not
        read as a figure."""
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        if not math.isfinite(value) or value < 0:
            return None
        return float(value)

    @staticmethod
    def _rate(count: float | None, seconds: float | None) -> float | None:
        if count is None or not seconds:
            return None
        return round(count / seconds, 3)

    def figures(self, body: object) -> dict[str, Any] | None:
        if not isinstance(body, Mapping):
            return None
        said: dict[str, Any] = {}
        for name in ("prompt_eval_count", "eval_count"):
            count = self._number(body.get(name))
            if count is not None:
                said[name] = int(count)
        for name, seconds in ReviewTimings._DURATIONS:
            nanoseconds = self._number(body.get(name))
            if nanoseconds is not None:
                said[seconds] = round(nanoseconds / ReviewTimings._NANOSECONDS, 3)
        said["prompt_tokens_per_second"] = self._rate(
            self._number(body.get("prompt_eval_count")), said.get("prompt_eval_seconds")
        )
        said["output_tokens_per_second"] = self._rate(
            self._number(body.get("eval_count")), said.get("eval_seconds")
        )
        reason = body.get("done_reason")
        if isinstance(reason, str):
            said["done_reason"] = reason
        return said
