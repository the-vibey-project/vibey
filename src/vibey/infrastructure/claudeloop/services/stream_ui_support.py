# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from vibey.infrastructure.claudeloop.models.stream_ui_state import StreamUiState
from vibey.infrastructure.claudeloop.services.buffering_stream_ui import BufferingStreamUi
from vibey.infrastructure.claudeloop.services.interfaces.stream_ui_support_interface import (
    StreamUiSupportInterface,
)


class StreamUiSupport(StreamUiSupportInterface):
    """Textual multi-pane stream UI — live, follow, and historical replay."""

    @staticmethod
    def iter_event_records(path: Path) -> Iterator[dict[str, Any]]:
        if not path.is_file():
            return
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue

    @staticmethod
    def dump_transcript(path: Path, *, file: Any = None) -> None:
        """Plain chronological transcript for non-TTY replay."""
        out = file or sys.stdout
        for record in StreamUiSupport.iter_event_records(path):
            et = record.get("event_type")
            payload = record.get("payload") or {}
            if et == "chatter.delta":
                out.write(str(payload.get("text") or ""))
            elif et == "chatter.prompt":
                out.write(f"\n--- prompt ---\n{payload.get('text') or payload.get('preview')}\n")
            elif et == "chatter.assistant":
                out.write(f"\n--- assistant ---\n{payload.get('text') or payload.get('preview')}\n")
        out.write("\n")

    @staticmethod
    def run_textual_app(
        *,
        events_path: Path,
        follow: bool = True,
        replay: bool = False,
        speed: float = 1.0,
        initial: StreamUiState | None = None,
        live_source: BufferingStreamUi | None = None,
        stdout_isatty: Callable[[], bool] | None = None,
        app_factory: Callable[..., Any] | None = None,
    ) -> None:
        """Launch the full-screen Textual app (requires a TTY)."""
        from vibey.infrastructure.claudeloop.services.stream_app import StreamApp

        if not (stdout_isatty or sys.stdout.isatty)():
            raise RuntimeError("stream UI requires a TTY; use --replay for a plain transcript dump")

        app = (app_factory or StreamApp)(
            events_path=events_path,
            follow=follow,
            replay=replay,
            speed=speed,
            initial=initial or StreamUiState(),
            live_source=live_source,
        )
        app.run()

    @staticmethod
    def follow_events_plain(
        path: Path,
        *,
        poll_seconds: float = 0.25,
        follow: bool = True,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        offset = 0
        while True:
            if path.is_file():
                with path.open("r", encoding="utf-8") as f:
                    f.seek(offset)
                    chunk = f.read()
                    if chunk:
                        for line in chunk.splitlines():
                            try:
                                record = json.loads(line)
                            except json.JSONDecodeError:
                                continue
                            et = record.get("event_type")
                            payload = record.get("payload") or {}
                            if et == "chatter.delta":
                                sys.stdout.write(str(payload.get("text") or ""))
                                sys.stdout.flush()
                            elif et and str(et).startswith("chatter."):
                                body = payload.get("text") or payload.get("preview") or ""
                                sys.stdout.write(f"\n[{et}] {body}\n")
                                sys.stdout.flush()
                        offset = f.tell()
            if not follow:
                return
            sleep(poll_seconds)
