# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run directory is tailed, written to and summarised apart from the adapter (#421)."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.run_dir_tailer import RunDirTailer
from vibey.infrastructure.engine.services.run_inbox import RunInbox
from vibey.infrastructure.engine.services.stop_summary_reader import StopSummaryReader

_DESCRIPTOR = ClaudeloopLocalDescriptors.by_engine_id()[EngineId.CLAUDELOOP]


async def test_a_finished_run_is_tailed_to_its_last_line(tmp_path: Path) -> None:
    (tmp_path / "events.jsonl").write_text(
        '{"event_type": "finished", "payload": {"success": true}}'
    )
    (tmp_path / "meta.json").write_text('{"status": "finished"}')
    tailer = RunDirTailer(_DESCRIPTOR, files=PlainFiles(), events_wait_seconds=0.0)

    events = [e async for e in tailer.tail(tmp_path, run_id=uuid4(), exit_code=lambda: None)]

    assert [e.payload["complete"] for e in events] == [True]


def test_a_prompt_and_a_stop_land_in_the_inbox(tmp_path: Path) -> None:
    inbox = RunInbox(tmp_path, files=PlainFiles(), engine_id=EngineId.CLAUDELOOP)

    prompt = inbox.write_prompt("hello", now=False)
    stop = inbox.write_stop()

    assert prompt.name.endswith("-prompt-at-break.json") and stop.name.endswith("-stop.cmd.json")
    assert json.loads(prompt.read_text()) == {"command": "prompt-at-break", "text": "hello"}
    assert json.loads(stop.read_text()) == {"type": "stop"}


async def test_the_stop_summary_says_whether_the_work_was_completed(tmp_path: Path) -> None:
    reader = StopSummaryReader(_DESCRIPTOR.done_marker, files=PlainFiles(), wait_seconds=0.01)

    assert await reader.read(tmp_path) == ("", False)
    (tmp_path / "stop-summary.md").write_text(f"all done {_DESCRIPTOR.done_marker}")
    assert (await reader.read(tmp_path))[1] is True
