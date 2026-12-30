# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A run directory is tailed, written to and summarised apart from the adapter (#421)."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest
from structlog.testing import capture_logs

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.run_dir_tailer import RunDirTailer
from vibey.infrastructure.engine.services.run_inbox import RunInbox
from vibey.infrastructure.engine.services.run_status_file import RunStatusFile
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


class _LateVerdict(PlainFiles):
    """A run whose `meta.json` says it is over before its verdict is written.

    The verdict is appended on the tailer's third look at the status: after it has
    seen the run as over, and more than one poll later. No clock is involved.
    """

    def __init__(self, events: Path) -> None:
        self.events = events
        self.status_reads = 0

    def read_text(self, path: Path) -> str | None:
        if path.name == "meta.json":
            self.status_reads += 1
            if self.status_reads == 3:
                with self.events.open("a") as handle:
                    handle.write('{"event_type": "finished", "payload": {"success": true}}\n')
        return super().read_text(path)


async def test_a_verdict_written_after_the_terminal_status_is_still_read(tmp_path: Path) -> None:
    (tmp_path / "events.jsonl").write_text('{"event_type": "turn.completed", "payload": {}}\n')
    (tmp_path / "meta.json").write_text('{"status": "finished"}')
    files = _LateVerdict(tmp_path / "events.jsonl")
    tailer = RunDirTailer(_DESCRIPTOR, files=files, events_wait_seconds=0.0)

    events = [e async for e in tailer.tail(tmp_path, run_id=uuid4(), exit_code=lambda: None)]

    assert [e.payload.get("complete") for e in events][-1] is True


@pytest.mark.parametrize("exit_code", [0, None], ids=["process-gone", "grace-over"])
async def test_a_run_that_ends_with_no_verdict_still_ends_and_says_so(
    tmp_path: Path, exit_code: int | None
) -> None:
    (tmp_path / "events.jsonl").write_text('{"event_type": "turn.completed", "payload": {}}\n')
    (tmp_path / "meta.json").write_text('{"status": "stopped"}')
    # With the process gone no grace is waited out; with it alive the grace is none.
    tailer = RunDirTailer(
        _DESCRIPTOR,
        files=PlainFiles(),
        events_wait_seconds=0.0,
        verdict_grace_seconds=60.0 if exit_code == 0 else 0.0,
    )

    with capture_logs() as logs:
        events = [
            e async for e in tailer.tail(tmp_path, run_id=uuid4(), exit_code=lambda: exit_code)
        ]

    assert len(events) == 1
    assert [e["event"] for e in logs] == ["run_ended_without_verdict"]


@pytest.mark.parametrize(
    ("meta", "status"),
    [('{"status": "failed"}', "failed"), ("[]", None), ('{"status": 3}', None), ("{", None)],
)
def test_a_run_status_is_read_or_is_unknown(tmp_path: Path, meta: str, status: str | None) -> None:
    (tmp_path / "meta.json").write_text(meta)

    assert RunStatusFile(PlainFiles()).read(tmp_path) == status
    assert RunStatusFile(PlainFiles()).read(tmp_path / "absent") is None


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
