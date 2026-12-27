# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import os
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.interfaces.jsonl_wire_log_interface import (
    JsonlWireLogInterface,
)
from vibey.infrastructure.engine.services.stream_redactor import StreamRedactor
from vibey.infrastructure.engine.services.wire_log import WireLog


class JsonlWireLog(JsonlWireLogInterface):
    """Appends wire records to one file. Diagnostics never fail the work: the first write
    error is said once on stderr and the log goes quiet for the rest of the process."""

    def __init__(
        self,
        path: Path,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._path = path
        self._clock = clock
        self._handle: Any = None
        self._failed = False
        self._open: dict[tuple[str, int], dict[str, StreamRedactor]] = {}

    @property
    def path(self) -> Path:
        return self._path

    def request(self, call: str, attempt: int, url: str, payload: Mapping[str, object]) -> None:
        self._write("request", call, attempt, url=url, payload=dict(payload))

    def chunk(self, call: str, attempt: int, *, content: str, thinking: str) -> None:
        streams = self._open.setdefault((call, attempt), {})
        pieces: dict[str, str] = {}
        for field, text in (("content", content), ("thinking", thinking)):
            if text:
                released = streams.setdefault(field, StreamRedactor()).feed(text)
                if released:
                    pieces[field] = released
        if pieces:
            self._emit("chunk", call, attempt, pieces)

    def response(
        self, call: str, attempt: int, body: Mapping[str, object], elapsed_seconds: float
    ) -> None:
        self._flush(call, attempt)
        self._write("response", call, attempt, elapsed_s=round(elapsed_seconds, 3), body=dict(body))

    def error(self, call: str, attempt: int, error: BaseException, elapsed_seconds: float) -> None:
        self._flush(call, attempt)
        self._write(
            "error",
            call,
            attempt,
            elapsed_s=round(elapsed_seconds, 3),
            error_type=type(error).__name__,
            error=str(error),
        )

    def _flush(self, call: str, attempt: int) -> None:
        streams = self._open.pop((call, attempt), {})
        pieces = {field: text for field, redactor in streams.items() if (text := redactor.flush())}
        if pieces:
            self._emit("chunk", call, attempt, pieces)

    def _write(self, kind: str, call: str, attempt: int, **fields: object) -> None:
        self._emit(kind, call, attempt, CredentialRedactor.redact_payload(fields))

    def _emit(self, kind: str, call: str, attempt: int, fields: Mapping[str, object]) -> None:
        if self._failed:
            return
        record = {
            "v": WireLog.WIRE_LOG_VERSION,
            "ts": self._clock().isoformat(),
            "kind": kind,
            "call": call,
            "attempt": attempt,
            **fields,
        }
        try:
            if self._handle is None:
                self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                descriptor = os.open(self._path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                self._handle = os.fdopen(descriptor, "a", encoding="utf-8")
            self._handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._handle.flush()
        except OSError as exc:
            self._failed = True
            sys.stderr.write(f"vibey: the LLM wire log {self._path} cannot be written ({exc})\n")
