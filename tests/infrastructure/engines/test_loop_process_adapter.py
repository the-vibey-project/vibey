# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/engines/loop_process_adapter.py.

Tests the LoopProcessAdapter's file-based operations (snapshot, send_prompt,
stop, classify, attribute) without spawning real subprocesses.
"""

import asyncio
import dataclasses
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

from tests.infrastructure.process.escapes import WAIT_HOLDS_THE_PIPES
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.classify_support import ClassifySupport
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter


@pytest.fixture(autouse=True)
def _isolated_session_registry():  # type: ignore[no-untyped-def]
    """The session registry is module-global, like the worker process it serves. A test
    that leaves a process in it hands that process to whatever runs next -- in CI, a worker
    shutdown then awaited another test's process from a different event loop and exited 1.
    Each test here starts and ends with it empty."""
    LoopProcessAdapter._active_processes.clear()
    yield
    LoopProcessAdapter._active_processes.clear()


def _make_handle(run_dir: Path) -> RunHandle:
    return RunHandle(
        run_id=uuid4(),
        engine_id=EngineId.CLAUDELOOP,
        run_dir=run_dir,
        pid=None,
    )


def test_exit_code_wind_down_is_75() -> None:
    assert Engine.EXIT_CODE_WIND_DOWN == 75


def test_descriptor_property() -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    assert adapter.descriptor is ClaudeloopLocalDescriptors.CLAUDELOOP


def test_classify_credits_exhausted() -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    result = adapter.classify(ClassifySupport.CREDITS_FIXTURES[EngineId.CLAUDELOOP])
    assert isinstance(result, CreditsExhausted)


def test_attribute_normal_exit() -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    result = adapter.attribute(0, "")
    assert result == FailureClass.WORK


def test_attribute_wind_down() -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    result = adapter.attribute(75, "")
    assert isinstance(result, FailureClass)


def test_diagnostic_tail_reads_and_releases_child_output(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    handle = _make_handle(tmp_path)

    assert adapter.diagnostic_tail(handle) == ""
    missing_stdout = (tmp_path / "missing-stdout").open("w", encoding="utf-8")
    empty_stderr = (tmp_path / "empty-stderr").open("w", encoding="utf-8")
    Path(missing_stdout.name).unlink()
    LoopProcessAdapter._diagnostic_files[handle.run_id] = (missing_stdout, empty_stderr)
    assert adapter.diagnostic_tail(handle) == ""
    adapter.release_diagnostics(handle)

    stdout_path = tmp_path / "stdout"
    stderr_path = tmp_path / "stderr"
    stdout_file = stdout_path.open("w", encoding="utf-8")
    stderr_file = stderr_path.open("w", encoding="utf-8")
    stdout_file.write("work output\n")
    stderr_file.write("engine traceback\n")
    stdout_file.flush()
    stderr_file.flush()
    LoopProcessAdapter._diagnostic_files[handle.run_id] = (stdout_file, stderr_file)

    assert adapter.diagnostic_tail(handle) == "[stderr] engine traceback\n[stdout] work output"
    adapter.release_diagnostics(handle)
    assert handle.run_id not in LoopProcessAdapter._diagnostic_files
    adapter.release_diagnostics(handle)


async def test_send_prompt_writes_inbox_file(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / ".claudeloop" / "runs" / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    await adapter.send_prompt(handle, "Hello from test", now=True)

    inbox = run_dir / "inbox"
    assert inbox.is_dir()
    files = list(inbox.iterdir())
    assert len(files) == 1
    content = json.loads(files[0].read_text())
    assert content["command"] == "prompt-now"
    assert content["text"] == "Hello from test"


async def test_send_prompt_at_break(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / ".claudeloop" / "runs" / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    await adapter.send_prompt(handle, "Later prompt", now=False)

    inbox = run_dir / "inbox"
    files = list(inbox.iterdir())
    content = json.loads(files[0].read_text())
    assert content["command"] == "prompt-at-break"


async def test_snapshot_returns_ref_when_file_exists(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    snapshot_dir = run_dir / "snapshots"
    snapshot_dir.mkdir(parents=True)
    snapshot_file = snapshot_dir / "latest.json"
    snapshot_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "session_id": "sess-123",
            }
        )
    )

    ref = await adapter.snapshot(handle)

    assert ref is not None
    assert ref.schema_version == 1
    assert ref.session_id == "sess-123"


async def test_snapshot_returns_none_when_missing(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    ref = await adapter.snapshot(handle)
    assert ref is None


async def test_snapshot_returns_none_on_invalid_json(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    snapshot_dir = run_dir / "snapshots"
    snapshot_dir.mkdir(parents=True)
    (snapshot_dir / "latest.json").write_text("{invalid json")

    ref = await adapter.snapshot(handle)
    assert ref is None


async def test_stop_writes_stop_signal(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    # Write a summary so stop() doesn't wait 30 seconds
    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text("Run stopped normally.")

    summary = await adapter.stop(handle)

    assert summary.run_id == handle.run_id
    assert summary.complete is False  # no done marker
    assert "stopped" in summary.summary.lower() or "Run stopped" in summary.summary


async def test_stop_detects_done_marker(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text(f"All done! {ClaudeloopLocalDescriptors.CLAUDELOOP.done_marker}")

    summary = await adapter.stop(handle)
    assert summary.complete is True


async def test_preflight_not_installed(tmp_path: Path) -> None:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.services.engine_descriptor import EngineDescriptor

    fake_desc = EngineDescriptor(
        engine_id=EngineId.CLAUDELOOP,
        binary="vibey_test_nonexistent_binary_12345",
        min_version="0.1.0",
        state_dir=".test",
        done_marker="TEST_DONE",
        auth_env=("TEST_KEY",),
        capabilities=frozenset(),
        effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
        session_verb="sessions",
        isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=5.0,
        context_window=100_000,
    )
    adapter = LoopProcessAdapter(descriptor=fake_desc)

    result = await adapter.preflight()

    assert result.installed is False
    assert result.version is None


def test_adapter_works_with_any_descriptor() -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CODEXLOOP)
    assert adapter.descriptor.engine_id == EngineId.CODEXLOOP


def test_render_plan_adds_codexloop_checkbox_without_losing_prompt() -> None:
    prompt = "Implement work item ws\n\nRun every verification gate."

    rendered = LoopProcessAdapter._render_plan(ClaudeloopLocalDescriptors.CODEXLOOP, prompt)

    assert rendered.startswith("# Work Plan\n\n- [ ] Implement work item ws\n")
    assert "## Instructions\n\nVoice contract (mandatory, with no exceptions)" in rendered
    assert rendered.endswith(f"{prompt}\n")


def test_render_plan_preserves_other_engine_prompts() -> None:
    rendered = LoopProcessAdapter._render_plan(
        ClaudeloopLocalDescriptors.CLAUDELOOP, "plain prompt"
    )
    assert "Voice contract (mandatory, with no exceptions)" in rendered
    assert rendered.endswith("plain prompt")


def test_render_plan_handles_an_empty_codexloop_prompt() -> None:
    assert "- [ ] Complete task" in LoopProcessAdapter._render_plan(
        ClaudeloopLocalDescriptors.CODEXLOOP, ""
    )


def _make_fake_binary(tmp_path: Path, name: str, script: str) -> Path:
    """Create a fake binary script and add its directory to PATH."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    binary = bin_dir / name
    binary.write_text(f"#!/bin/sh\n{script}\n")
    binary.chmod(0o755)
    return bin_dir


def test_help_text_returns_none_when_binary_not_found() -> None:
    fake_desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
        engine_id=EngineId.CLAUDELOOP,
        binary="vibey_test_nonexistent_binary_for_help_text",
        min_version="0.1.0",
        state_dir=".test",
        done_marker="TEST_DONE",
        auth_env=("TEST_KEY",),
        capabilities=frozenset(),
        effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
        session_verb="sessions",
        isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=5.0,
        context_window=100_000,
    )
    adapter = LoopProcessAdapter(descriptor=fake_desc)
    assert adapter.help_text is None


def test_help_text_fetches_and_caches_real_output(tmp_path: Path) -> None:
    import os

    bin_dir = _make_fake_binary(
        tmp_path,
        "fakecli_help1",
        'printf "\\033[1musage: fakecli_help1 run [OPTIONS] --my-flag <str>\\033[0m\\n"',
    )
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli_help1",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        help_text = adapter.help_text

        assert help_text is not None
        assert "\x1b" not in help_text
        assert "--my-flag" in help_text
    finally:
        os.environ["PATH"] = old_path


def test_help_text_is_cached_after_first_fetch(tmp_path: Path) -> None:
    """A binary invoked once for --help, not once per access."""
    import os

    counter_file = tmp_path / "invocation_count"
    bin_dir = _make_fake_binary(
        tmp_path,
        "fakecli_help2",
        f'printf x >> {counter_file}\necho "usage: fakecli_help2 run [OPTIONS]"',
    )
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli_help2",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        first = adapter.help_text
        second = adapter.help_text

        assert first == second
        assert counter_file.read_text() == "x"  # invoked exactly once
    finally:
        os.environ["PATH"] = old_path


def test_help_text_returns_none_on_subprocess_error(tmp_path: Path) -> None:
    import os
    from unittest.mock import patch

    bin_dir = _make_fake_binary(tmp_path, "fakecli_help3", 'echo "usage: fakecli_help3"')
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli_help3",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        with patch("subprocess.run", side_effect=OSError("boom")):
            assert adapter.help_text is None
    finally:
        os.environ["PATH"] = old_path


def _help_descriptor(binary: str) -> EngineDescriptor:
    return ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
        engine_id=EngineId.CLAUDELOOP,
        binary=binary,
        min_version="0.1.0",
        state_dir=".test",
        done_marker="TEST_DONE",
        auth_env=("TEST_KEY",),
        capabilities=frozenset(),
        effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
        session_verb="sessions",
        isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=5.0,
        context_window=100_000,
    )


def test_help_text_gives_up_when_the_binary_outlasts_the_help_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The probe's budget is the adapter's `help_timeout`, not a constant: a `--help` that
    takes longer is killed and reads as no help text (which conformance treats as every flag
    missing), and the same binary is read in full when the budget is wide enough."""
    bin_dir = _make_fake_binary(
        tmp_path, "fakecli_help_slow", 'sleep 2\necho "usage: fakecli_help_slow --slow-flag"'
    )
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    descriptor = _help_descriptor("fakecli_help_slow")

    assert LoopProcessAdapter(descriptor=descriptor, help_timeout=0.3).help_text is None
    wide = LoopProcessAdapter(descriptor=descriptor, help_timeout=30.0).help_text
    assert wide is not None
    assert "--slow-flag" in wide


def test_the_default_help_timeout_is_wider_than_a_busy_machine_needs() -> None:
    """It was 10 seconds, hard-coded; a loaded host (the suite under xdist, a push hook with
    other work running) took longer and the engine's flags read as absent."""
    assert LoopProcessAdapter(descriptor=_help_descriptor("fakecli")).help_timeout >= 30.0


def test_help_text_uses_the_isolated_engine_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os
    import subprocess
    from unittest.mock import patch

    bin_dir = _make_fake_binary(tmp_path, "fakecli_help_env", 'echo "usage: fakecli_help_env"')
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    monkeypatch.setenv("VIRTUAL_ENV", "/orchestrator/.venv")
    monkeypatch.setenv("PYTHONPATH", "/orchestrator/src")
    desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
        engine_id=EngineId.CLAUDELOOP,
        binary="fakecli_help_env",
        min_version="0.1.0",
        state_dir=".test",
        done_marker="TEST_DONE",
        auth_env=("TEST_KEY",),
        capabilities=frozenset(),
        effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
        session_verb="sessions",
        isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=5.0,
        context_window=100_000,
    )
    adapter = LoopProcessAdapter(descriptor=desc, env_overlay={"ENGINE_BACKEND": "test"})

    completed = subprocess.CompletedProcess(
        args=[], returncode=0, stdout="usage: fakecli_help_env", stderr=""
    )
    with patch("subprocess.run", return_value=completed) as run:
        assert adapter.help_text == "usage: fakecli_help_env"

    help_env = run.call_args.kwargs["env"]
    assert "VIRTUAL_ENV" not in help_env
    assert "PYTHONPATH" not in help_env
    assert help_env["ENGINE_BACKEND"] == "test"
    assert help_env["COLUMNS"] == "250"
    assert help_env["LINES"] == "50"
    assert help_env["NO_COLOR"] == "1"


async def test_tail_yields_translated_events(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
        '{"event_type":"chatter.assistant","at":"2026-01-01T00:00:01+00:00","payload":{"text":"hi"}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 2
    assert events[0].kind == "SessionSeeded"
    # chatter.assistant echoes a turn's text; only turn.completed is a turn.
    assert events[1].kind == "TranscriptRecorded"


async def test_tail_skips_unknown_event_types(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"totally.unknown","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
        '{"event_type":"run.started","at":"2026-01-01T00:00:01+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_skips_events_missing_type(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"payload":{"no":"type"}}\n'
        '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1


async def test_tail_skips_invalid_json_lines(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        "not valid json\n"
        '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1


_STARTED_LINE = '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}'


async def _collect_events(adapter: LoopProcessAdapter, handle: RunHandle) -> list[EngineEvent]:
    return [event async for event in adapter.tail(handle)]


async def test_tail_delivers_a_line_flushed_in_two_pieces(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    events_path = run_dir / "events.jsonl"
    half = len(_STARTED_LINE) // 2
    events_path.write_text(_STARTED_LINE[:half])

    task = asyncio.create_task(_collect_events(adapter, handle))
    await asyncio.sleep(0.7)  # at least one poll sees only the half line
    with events_path.open("a") as out:
        out.write(_STARTED_LINE[half:] + "\n")
    (run_dir / "meta.json").write_text('{"status":"finished"}')
    events = await asyncio.wait_for(task, timeout=5)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_delivers_a_final_line_with_no_newline_after_terminal_status(
    tmp_path: Path,
) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    (run_dir / "events.jsonl").write_text(_STARTED_LINE)
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = await asyncio.wait_for(_collect_events(adapter, handle), timeout=5)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_still_skips_a_complete_invalid_line_once(tmp_path: Path) -> None:
    from structlog.testing import capture_logs

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    events_path = run_dir / "events.jsonl"
    events_path.write_text("not valid json\n")

    with capture_logs() as logs:
        task = asyncio.create_task(_collect_events(adapter, handle))
        await asyncio.sleep(1.2)  # two polls see the same complete invalid line
        with events_path.open("a") as out:
            out.write(_STARTED_LINE + "\n")
        (run_dir / "meta.json").write_text('{"status":"finished"}')
        events = await asyncio.wait_for(task, timeout=5)

    assert len(events) == 1
    assert [log["event"] for log in logs].count("event_parse_failed") == 1


async def test_tail_reads_once_more_at_terminal_status_so_a_final_line_is_not_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The engine appends its last line and writes `finished` after the poll's read.

    Deterministic form of the race: the first read_new returns nothing, but by the time
    it returns the engine has appended a complete line and written the terminal status.
    """
    from vibey.infrastructure.engine.services.events_tail import EventsTail

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    events_path = run_dir / "events.jsonl"
    events_path.write_text("")
    real_read_new = EventsTail.read_new
    calls = {"n": 0}

    def racing_read_new(self: EventsTail) -> list[str]:
        calls["n"] += 1
        if calls["n"] == 1:
            with events_path.open("a") as out:
                out.write(_STARTED_LINE + "\n")
            (run_dir / "meta.json").write_text('{"status":"finished"}')
            return []
        return real_read_new(self)

    monkeypatch.setattr(EventsTail, "read_new", racing_read_new)

    events = await asyncio.wait_for(_collect_events(adapter, handle), timeout=5)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_skips_a_valid_json_line_that_is_not_an_object(tmp_path: Path) -> None:
    from structlog.testing import capture_logs

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    (run_dir / "events.jsonl").write_text("[1]\nnull\n" + _STARTED_LINE + "\n")
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    with capture_logs() as logs:
        events = await asyncio.wait_for(_collect_events(adapter, handle), timeout=5)

    assert len(events) == 1
    assert [log["event"] for log in logs].count("event_parse_failed") == 2
    assert "tail_error" not in [log["event"] for log in logs]


async def test_tail_skips_blank_lines(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '\n   \n{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1


async def test_tail_returns_immediately_when_events_file_missing(tmp_path: Path) -> None:
    """tail() must return without blocking when events.jsonl never appears."""
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, events_wait_seconds=0.05
    )
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events: list[object] = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert events == []


async def test_tail_uses_kind_field_fallback(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text('{"kind":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n')

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_uses_timestamp_field_fallback(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"run.started","timestamp":"2026-06-15T12:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].at.year == 2026


async def test_tail_defaults_timestamp_to_now(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text('{"event_type":"run.started","payload":{}}\n')

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].at is not None


async def test_stop_extracts_remaining_work_from_snapshot(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text("Stopping run.")

    snapshot_dir = run_dir / "snapshots"
    snapshot_dir.mkdir(parents=True)
    (snapshot_dir / "latest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "remaining_work": ["task-a", "task-b"],
            }
        )
    )

    summary = await adapter.stop(handle)
    assert summary.remaining_work == ("task-a", "task-b")


async def test_stop_handles_missing_summary(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, stop_summary_wait_seconds=0.05
    )
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    summary = await adapter.stop(handle)
    assert summary.complete is False
    assert str(handle.run_id) in summary.summary


async def test_stop_handles_invalid_snapshot_json(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text("Done.")

    snapshot_dir = run_dir / "snapshots"
    snapshot_dir.mkdir(parents=True)
    (snapshot_dir / "latest.json").write_text("{bad json")

    summary = await adapter.stop(handle)
    assert summary.remaining_work == ()


async def test_communicate_reaps_an_already_exited_process_on_error() -> None:
    """The probe already exited, so its group is gone: the kill finds no one (ESRCH),
    the reap returns at once, and the original error still propagates."""
    import asyncio

    from structlog.testing import capture_logs

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    process = await adapter._spawn(
        "/bin/sh",
        "-c",
        "exit 1",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    await process.wait()

    async def failing_communicate() -> tuple[bytes, bytes]:
        raise RuntimeError("communication failed")

    process.communicate = failing_communicate  # type: ignore[method-assign]

    with capture_logs() as logs, pytest.raises(RuntimeError, match="communication failed"):
        await adapter._communicate(process, timeout=1.0)

    assert process.returncode == 1
    assert logs == []


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # pragma: no cover - a reused pid owned by someone else
        return True
    return True


async def _gone(pid: int, *, within: float = 5.0) -> bool:
    """An orphaned descendant is reaped by init/launchd, not by us, so poll."""
    import asyncio

    deadline = asyncio.get_running_loop().time() + within
    while _alive(pid):
        if asyncio.get_running_loop().time() > deadline:
            return False
        await asyncio.sleep(0.05)
    return True


async def _session(adapter: LoopProcessAdapter, tmp_path: Path, script: str):  # type: ignore[no-untyped-def]
    """A real session in its own group, as `start` spawns one, whose shell leaves a
    background child behind; returns the process and that child's pid."""
    import asyncio
    import subprocess

    tmp_path.mkdir(parents=True, exist_ok=True)
    pidfile = tmp_path / "child.pid"
    process = await adapter._spawn(
        "/bin/sh",
        "-c",
        f"sleep 60 & echo $! > {pidfile}; {script}",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(100):
        if pidfile.exists() and pidfile.read_text().strip():
            break
        await asyncio.sleep(0.02)
    return process, int(pidfile.read_text())


def _stopped_handle(tmp_path: Path) -> RunHandle:
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    (run_dir / "stop-summary.md").write_text("Stopped.")
    return _make_handle(run_dir)


async def test_stop_ends_a_session_that_ignores_the_stop_file_and_its_whole_group(
    tmp_path: Path,
) -> None:
    """stop() used to terminate only the runner itself: anything the runner started
    -- a test server, a background shell -- kept running, and a paid one kept spending."""
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, stop_grace_seconds=0.2
    )
    handle = _stopped_handle(tmp_path)
    process, child = await _session(adapter, tmp_path, "wait")
    LoopProcessAdapter._active_processes[handle.run_id] = process

    await adapter.stop(handle)

    assert process.returncode is not None
    assert await _gone(child)
    assert handle.run_id not in LoopProcessAdapter._active_processes


async def test_stop_ends_what_a_runner_that_exited_left_behind(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, stop_grace_seconds=0.2
    )
    handle = _stopped_handle(tmp_path)
    process, child = await _session(adapter, tmp_path, "exit 0")
    await process.wait()
    assert _alive(child)  # the runner is gone; its background child is not
    LoopProcessAdapter._active_processes[handle.run_id] = process

    await adapter.stop(handle)

    assert await _gone(child)


async def test_stop_waits_out_the_grace_for_a_runner_that_exits_on_its_own(
    tmp_path: Path,
) -> None:
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, stop_grace_seconds=5.0
    )
    handle = _stopped_handle(tmp_path)
    process, child = await _session(adapter, tmp_path, "sleep 0.1; exit 3")
    LoopProcessAdapter._active_processes[handle.run_id] = process

    await adapter.stop(handle)

    assert process.returncode == 3  # it exited on its own, not by our signal
    assert await _gone(child)


async def test_worker_shutdown_ends_every_session_still_running(tmp_path: Path) -> None:
    """A session runs in its own group, so a Ctrl-C of the worker no longer reaches it;
    the worker ends every live session on its way out instead."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    first, first_child = await _session(adapter, tmp_path / "a", "wait")
    second, second_child = await _session(adapter, tmp_path / "b", "wait")
    first_id, second_id = uuid4(), uuid4()
    LoopProcessAdapter._active_processes[first_id] = first
    LoopProcessAdapter._active_processes[second_id] = second

    ended = await LoopProcessAdapter.end_active_sessions()

    assert ended == 2
    assert first.returncode is not None and second.returncode is not None
    assert await _gone(first_child) and await _gone(second_child)
    assert (
        first_id not in LoopProcessAdapter._active_processes
        and second_id not in LoopProcessAdapter._active_processes
    )


def test_stop_grace_must_be_a_real_bound() -> None:
    for bad in (0.0, -1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="stop grace"):
            LoopProcessAdapter(
                descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, stop_grace_seconds=bad
            )


async def test_start_raises_process_error_on_spawn_failure(tmp_path: Path) -> None:
    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.models.process_error import ProcessError

    fake_desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
        engine_id=EngineId.CLAUDELOOP,
        binary="vibey_test_nonexistent_binary_12345",
        min_version="0.1.0",
        state_dir=".test",
        done_marker="TEST_DONE",
        auth_env=("TEST_KEY",),
        capabilities=frozenset(),
        effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
        session_verb="sessions",
        isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=5.0,
        context_window=100_000,
    )
    adapter = LoopProcessAdapter(descriptor=fake_desc)

    import pytest

    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="test prompt",
        effort=Effort.STANDARD,
        isolation=IsolationLevel.WORKTREE,
    )

    with pytest.raises(ProcessError, match="Failed to spawn"):
        await adapter.start(spec)


async def test_preflight_installed_with_doctor_ok(tmp_path: Path, monkeypatch: object) -> None:
    import os

    bin_dir = _make_fake_binary(tmp_path, "fakecli", 'echo "fakecli 1.2.3"')
    doctor_path = bin_dir / "fakecli"
    doctor_path.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = '--version' ]; then echo 'fakecli 1.2.3';"
        " elif [ \"$1\" = 'doctor' ]; then exit 0; fi\n"
    )
    doctor_path.chmod(0o755)

    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)
        result = await adapter.preflight()

        assert result.installed is True
        assert result.version == "1.2.3"
        assert result.auth_ok is True
    finally:
        os.environ["PATH"] = old_path


async def test_preflight_installed_doctor_fails_reports_detail(
    tmp_path: Path,
) -> None:
    import os

    bin_dir = _make_fake_binary(tmp_path, "fakecli2", 'echo "fakecli2 0.5.0"')
    doctor_path = bin_dir / "fakecli2"
    doctor_path.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--version" ]; then echo "fakecli2 0.5.0"; '
        'elif [ "$1" = "doctor" ]; then echo "auth error: bad token" >&2; exit 1; fi\n'
    )
    doctor_path.chmod(0o755)

    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli2",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("ENGINE_TEST_FAKE_AUTH_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)
        result = await adapter.preflight()

        assert result.installed is True
        assert result.version == "0.5.0"
        assert result.auth_ok is False
        assert "auth error" in result.detail
    finally:
        os.environ["PATH"] = old_path


async def test_preflight_version_timeout_still_checks_auth(tmp_path: Path) -> None:
    import os

    bin_dir = _make_fake_binary(tmp_path, "fakecli5", 'echo ""')
    doctor_path = bin_dir / "fakecli5"
    doctor_path.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--version" ]; then sleep 30; '
        'elif [ "$1" = "doctor" ]; then exit 0; fi\n'
    )
    doctor_path.chmod(0o755)

    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        import asyncio
        from unittest.mock import patch

        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli5",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        orig_wait_for = asyncio.wait_for
        call_count = 0

        async def _patched_wait_for(coro: object, *, timeout: float) -> object:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise TimeoutError("version check timed out")
            return await orig_wait_for(coro, timeout=timeout)

        with patch("asyncio.wait_for", _patched_wait_for):
            result = await adapter.preflight()

        assert result.installed is True
        assert result.version is None
        assert result.auth_ok is True
    finally:
        os.environ["PATH"] = old_path


async def _slow_version_adapter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **adapter_kwargs: float
) -> LoopProcessAdapter:
    """An adapter whose `--version` answers only after one second."""
    bin_dir = _make_fake_binary(tmp_path, "fakeslowver", 'echo ""')
    (bin_dir / "fakeslowver").write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--version" ]; then sleep 1; echo "fakeslowver 1.2.3"; fi\n'
        'if [ "$1" = "doctor" ]; then exit 0; fi\n'
    )
    (bin_dir / "fakeslowver").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ.get('PATH', '')}")
    desc = dataclasses.replace(ClaudeloopLocalDescriptors.CLAUDELOOP, binary="fakeslowver")
    return LoopProcessAdapter(descriptor=desc, **adapter_kwargs)


async def test_version_probe_budget_is_a_constructor_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A loaded machine can answer `--version` late. The budget is a constructor value
    (like `doctor_timeout`), so a caller that expects contention can widen it; a short
    one still gives up and reports no version rather than waiting."""
    short = await _slow_version_adapter(tmp_path, monkeypatch, version_timeout=0.2)
    assert (await short.preflight()).version is None

    generous = await _slow_version_adapter(tmp_path, monkeypatch, version_timeout=30.0)
    assert (await generous.preflight()).version == "1.2.3"


def test_version_probe_default_budget_is_unchanged() -> None:
    assert (
        LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP).version_timeout == 10.0
    )


async def test_preflight_doctor_exception_falls_back_to_env(tmp_path: Path) -> None:
    import os

    bin_dir = _make_fake_binary(tmp_path, "fakecli6", 'echo "fakecli6 2.0.0"')
    doctor_path = bin_dir / "fakecli6"
    doctor_path.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--version" ]; then echo "fakecli6 2.0.0"; '
        'elif [ "$1" = "doctor" ]; then sleep 60; fi\n'
    )
    doctor_path.chmod(0o755)

    old_path = os.environ.get("PATH", "")
    old_env = os.environ.get("ENGINE_TEST_FAKE_AUTH", None)
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    os.environ["ENGINE_TEST_FAKE_AUTH"] = "valid-key"
    try:
        import asyncio
        from unittest.mock import patch

        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli6",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("ENGINE_TEST_FAKE_AUTH",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        orig_wait_for = asyncio.wait_for
        call_count = 0

        async def _patched_wait_for(coro: object, *, timeout: float) -> object:
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise TimeoutError("doctor timed out")
            return await orig_wait_for(coro, timeout=timeout)

        with patch("asyncio.wait_for", _patched_wait_for):
            result = await adapter.preflight()

        assert result.installed is True
        assert result.version == "2.0.0"
        assert result.auth_ok is True
    finally:
        os.environ["PATH"] = old_path
        if old_env is None:
            os.environ.pop("ENGINE_TEST_FAKE_AUTH", None)
        else:
            os.environ["ENGINE_TEST_FAKE_AUTH"] = old_env


async def test_start_writes_plan_and_returns_handle(tmp_path: Path) -> None:
    import os

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    bin_dir = _make_fake_binary(tmp_path, "fakecli3", "sleep 60")
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli3",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        # worktree_path is deliberately its own subdirectory, distinct from
        # tmp_path itself (where the fake binary lives) -- start() must root
        # run_dir under the RunSpec's own worktree_path, not wherever the
        # adapter happens to be constructed from. This is the regression
        # case for a real bug where run_dir was rooted under a fixed
        # adapter-level base_dir instead, silently breaking every downstream
        # tail()/stop()/snapshot() lookup whenever the two paths diverged.
        worktree_path = tmp_path / "project"
        worktree_path.mkdir()
        spec = RunSpec(
            run_id=uuid4(),
            worktree_path=worktree_path,
            prompt="test prompt here",
            effort=Effort.STANDARD,
            isolation=IsolationLevel.WORKTREE,
        )

        handle = await adapter.start(spec)

        assert handle.run_id == spec.run_id
        assert handle.engine_id == EngineId.CLAUDELOOP
        assert handle.pid is not None
        assert handle.run_dir == worktree_path / desc.state_dir / "runs" / str(spec.run_id)

        plan_file = worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md"
        assert plan_file.exists()
        assert (
            plan_file.read_text()
            == f"{LoopProcessAdapter.MODEL_VOICE_CONTRACT}\n\ntest prompt here"
        )

        import signal

        if handle.pid:
            os.kill(handle.pid, signal.SIGTERM)
    finally:
        os.environ["PATH"] = old_path


async def test_start_skips_plan_for_resume(tmp_path: Path) -> None:
    import os

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    bin_dir = _make_fake_binary(tmp_path, "fakecli4", "sleep 60")
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    try:
        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli4",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        run_id = uuid4()
        spec = RunSpec(
            run_id=run_id,
            worktree_path=tmp_path,
            prompt="resume prompt",
            effort=Effort.STANDARD,
            isolation=IsolationLevel.WORKTREE,
            session_id="sess-existing",
        )

        handle = await adapter.start(spec)

        plan_dir = tmp_path / ".vibey" / "plans"
        assert not plan_dir.exists() or not (plan_dir / f"{run_id}.md").exists()

        import signal

        if handle.pid:
            os.kill(handle.pid, signal.SIGTERM)
    finally:
        os.environ["PATH"] = old_path


async def test_preflight_doctor_exception_no_env_reports_detail(tmp_path: Path) -> None:
    """When doctor raises and auth env vars aren't set, detail says so."""
    import os

    bin_dir = _make_fake_binary(tmp_path, "fakecli7", 'echo "fakecli7 3.0.0"')
    doctor_path = bin_dir / "fakecli7"
    doctor_path.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "--version" ]; then echo "fakecli7 3.0.0"; '
        'elif [ "$1" = "doctor" ]; then sleep 60; fi\n'
    )
    doctor_path.chmod(0o755)

    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}:{old_path}"
    os.environ.pop("ENGINE_TEST_MISSING_KEY_XYZ", None)
    try:
        import asyncio
        from unittest.mock import patch

        desc = ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="fakecli7",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("ENGINE_TEST_MISSING_KEY_XYZ",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        )
        adapter = LoopProcessAdapter(descriptor=desc)

        orig_wait_for = asyncio.wait_for
        call_count = 0

        async def _patched_wait_for(coro: object, *, timeout: float) -> object:
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise TimeoutError("doctor timed out")
            return await orig_wait_for(coro, timeout=timeout)

        with patch("asyncio.wait_for", _patched_wait_for):
            result = await adapter.preflight()

        assert result.installed is True
        assert result.auth_ok is False
        assert "ENGINE_TEST_MISSING_KEY_XYZ" in result.detail
    finally:
        os.environ["PATH"] = old_path


async def test_tail_polls_until_complete(tmp_path: Path) -> None:
    """When meta.json isn't present initially, tail sleeps and retries."""
    import asyncio

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"

    async def _write_meta_after_delay() -> None:
        await asyncio.sleep(0.6)
        meta_path.write_text('{"status":"running"}')
        await asyncio.sleep(0.6)
        meta_path.write_text('{"status":"finished"}')

    task = asyncio.create_task(_write_meta_after_delay())
    events: list[object] = []
    async for event in adapter.tail(handle):
        events.append(event)
    await task

    assert len(events) == 1


async def test_tail_outer_exception_breaks_loop(tmp_path: Path) -> None:
    """When an unexpected error occurs in tail's outer loop, it breaks cleanly."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"run.started","at":"2026-01-01T00:00:00+00:00","payload":{}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text("{invalid json for meta}")

    events: list[object] = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1


async def test_tail_gives_up_when_process_exits_without_terminal_status(
    tmp_path: Path,
) -> None:
    """Regression: a process that exits (crash, early validation failure)
    without ever writing a terminal meta.json status must not hang tail()
    forever -- confirmed real via codexloop's own plan parser raising
    before it ever touches meta.json's status field. Bounded by wait_for so
    a regression fails this test loudly instead of hanging the suite."""
    import asyncio
    from types import SimpleNamespace

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text("")
    # meta.json exists but never carries a terminal (or any) status field --
    # exactly what codexloop's own meta.json looks like today.
    (run_dir / "meta.json").write_text('{"run_id": "x", "pid": 1}')

    LoopProcessAdapter._active_processes[handle.run_id] = SimpleNamespace(returncode=0)  # type: ignore[assignment]
    try:
        events2: list[object] = []
        async with asyncio.timeout(5.0):
            async for event in adapter.tail(handle):
                events2.append(event)
        assert events2 == []
    finally:
        LoopProcessAdapter._active_processes.pop(handle.run_id, None)


async def test_tail_delivers_a_final_unterminated_line_when_the_process_exits_without_status(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    (run_dir / "events.jsonl").write_text(_STARTED_LINE)

    LoopProcessAdapter._active_processes[handle.run_id] = SimpleNamespace(returncode=0)  # type: ignore[assignment]
    try:
        async with asyncio.timeout(5.0):
            events = await _collect_events(adapter, handle)
    finally:
        LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    assert len(events) == 1
    assert events[0].kind == "SessionSeeded"


async def test_tail_drops_an_unterminated_invalid_final_line_when_the_process_exits(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    (run_dir / "events.jsonl").write_text(_STARTED_LINE + '\n{"event_type":')

    LoopProcessAdapter._active_processes[handle.run_id] = SimpleNamespace(returncode=0)  # type: ignore[assignment]
    try:
        async with asyncio.timeout(5.0):
            events = await _collect_events(adapter, handle)
    finally:
        LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    assert len(events) == 1


async def test_tail_drops_an_unterminated_invalid_final_line_at_terminal_status(
    tmp_path: Path,
) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)
    (run_dir / "events.jsonl").write_text(_STARTED_LINE + '\n{"event_type":')
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = await asyncio.wait_for(_collect_events(adapter, handle), timeout=5)

    assert len(events) == 1


async def test_stop_remaining_work_round_trips_through_snapshot(tmp_path: Path) -> None:
    """stop() extracts remaining_work list from the snapshot file."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text("Run stopped normally.")

    snapshot_dir = run_dir / "snapshots"
    snapshot_dir.mkdir(parents=True)
    (snapshot_dir / "latest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "session_id": "sess-123",
                "remaining_work": ["task-a", "task-b"],
            }
        )
    )

    summary = await adapter.stop(handle)
    assert summary.remaining_work == ("task-a", "task-b")


@pytest.mark.parametrize(
    ("descriptor", "relative_inbox", "suffix", "payload"),
    [
        (ClaudeloopLocalDescriptors.CLAUDELOOP, Path("inbox"), ".cmd.json", {"type": "stop"}),
        (ClaudeloopLocalDescriptors.CODEXLOOP, Path("inbox"), ".json", {"kind": "stop"}),
        (ClaudeloopLocalDescriptors.QWENLOOP, Path("control/inbox"), ".json", {"type": "stop"}),
    ],
)
async def test_stop_writes_the_runner_control_contract(
    tmp_path: Path,
    descriptor,
    relative_inbox: Path,
    suffix: str,
    payload: dict[str, str],
) -> None:
    run_dir = tmp_path / descriptor.engine_id.value
    run_dir.mkdir(parents=True)
    (run_dir / "stop-summary.md").write_text("Run stopped normally.")

    await LoopProcessAdapter(descriptor=descriptor).stop(_make_handle(run_dir))

    files = list((run_dir / relative_inbox).glob(f"*{suffix}"))
    assert len(files) == 1
    assert json.loads(files[0].read_text()) == payload


async def test_stop_handles_corrupt_snapshot_gracefully(tmp_path: Path) -> None:
    """When snapshot exists but re-read fails, stop() still returns."""
    from vibey.application.engine.contracts.snapshot_ref import SnapshotRef

    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)

    corrupt_file = run_dir / "snapshots" / "latest.json"
    corrupt_file.parent.mkdir(parents=True)
    corrupt_file.write_text("{not valid json")

    fake_ref = SnapshotRef(path=corrupt_file, schema_version=1, session_id="s1")

    class _CorruptSnapshotAdapter(LoopProcessAdapter):
        async def snapshot(self, handle: RunHandle) -> SnapshotRef | None:
            return fake_ref

    adapter = _CorruptSnapshotAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    handle = _make_handle(run_dir)

    summary_path = run_dir / "stop-summary.md"
    summary_path.write_text("Run stopped normally.")

    summary = await adapter.stop(handle)

    assert summary.remaining_work == ()
    assert summary.complete is False


async def test_tail_enriches_verdict_with_done_marker(tmp_path: Path) -> None:
    """VerdictRendered events get done_marker injected into payload when missing."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    # claudeloop's "finished" event maps to VerdictRendered but doesn't have done_marker in payload
    events_path.write_text(
        '{"event_type":"finished","ts":"2026-01-01T00:00:00+00:00","payload":{"success":true,"reason":"Done"}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "VerdictRendered"
    # The adapter should inject the done_marker from the descriptor
    assert events[0].payload.get("done_marker") == "CLAUDELOOP_TASK_FULLY_COMPLETE"


async def test_tail_does_not_enrich_failed_verdict_with_done_marker(tmp_path: Path) -> None:
    """claudeloop's "finished" event_type covers both success and failure,
    distinguished only by payload["success"] -- a failed run must never get
    a done_marker injected, or conformance/production code would read a
    failed run as having completed successfully."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"finished","ts":"2026-01-01T00:00:00+00:00",'
        '"payload":{"success":false,"reason":"budget exhausted"}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"failed"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "VerdictRendered"
    assert "done_marker" not in events[0].payload


async def test_tail_does_not_enrich_verdict_missing_success_key(tmp_path: Path) -> None:
    """A VerdictRendered event whose payload has no "success" key at all
    (e.g. an engine like claudeloop, whose own structured-output schema uses
    "complete" instead) must not get a done_marker injected -- there is no
    positive confirmation of success to enrich from, and defaulting to True
    when the key is merely absent would incorrectly treat "we don't know"
    as "it succeeded"."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"finished","at":"2026-01-01T00:00:00+00:00",'
        '"payload":{"complete":false,"summary":"still working"}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "VerdictRendered"
    assert "done_marker" not in events[0].payload


async def test_tail_preserves_existing_done_marker(tmp_path: Path) -> None:
    """If an event already has done_marker in payload, don't overwrite it."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    events_path = run_dir / "events.jsonl"
    events_path.write_text(
        '{"event_type":"finished","at":"2026-01-01T00:00:00+00:00",'
        '"payload":{"done_marker":"CUSTOM_MARKER"}}\n'
    )

    meta_path = run_dir / "meta.json"
    meta_path.write_text('{"status":"finished"}')

    events = []
    async for event in adapter.tail(handle):
        events.append(event)

    assert len(events) == 1
    assert events[0].kind == "VerdictRendered"
    # Should preserve the existing done_marker, not overwrite with descriptor's
    assert events[0].payload.get("done_marker") == "CUSTOM_MARKER"


async def test_run_exit_code_reads_the_live_process_registry(tmp_path: Path) -> None:
    from types import SimpleNamespace

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    # No registered process (never started, or stop() already released it).
    assert adapter.run_exit_code(handle) is None

    LoopProcessAdapter._active_processes[handle.run_id] = SimpleNamespace(returncode=None)  # type: ignore[assignment]
    try:
        assert adapter.run_exit_code(handle) is None  # still running
        LoopProcessAdapter._active_processes[handle.run_id] = SimpleNamespace(returncode=75)  # type: ignore[assignment]
        assert adapter.run_exit_code(handle) == 75
    finally:
        LoopProcessAdapter._active_processes.pop(handle.run_id, None)


async def test_tail_normalizes_vendor_success_into_vibey_complete(tmp_path: Path) -> None:
    """claudeloop's verdicts say {"success": bool}; every vibey
    consumer reads {"complete": bool}. Caught live: a real claudeloop run
    finished its item, rendered success=true, and the implement handler
    still failed it as "did not report completion"."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    (run_dir / "events.jsonl").write_text(
        '{"event_type":"finished","ts":"2026-01-01T00:00:00+00:00",'
        '"payload":{"success":true,"reason":"Done"}}\n'
        '{"event_type":"finished","ts":"2026-01-01T00:00:01+00:00",'
        '"payload":{"success":false,"reason":"Nope"}}\n'
    )
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = [event async for event in adapter.tail(handle)]

    assert [e.payload.get("complete") for e in events] == [True, False]


async def test_tail_reads_sovereign_completed_and_failed_as_the_verdict(tmp_path: Path) -> None:
    """qwenloop and gptossloop end a run with a bare {"type": "completed"}
    or {"type": "failed"}: the event's name is the verdict. Caught live by
    the ULTRA proof run -- every sovereign BUILD session read as "did not
    report completion"."""
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.QWENLOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    (run_dir / "events.jsonl").write_text(
        '{"type":"completed","ts":"2026-01-01T00:00:00+00:00","turn":3}\n'
        '{"type":"failed","ts":"2026-01-01T00:00:01+00:00","error":"boom"}\n'
        '{"type":"completed","ts":"2026-01-01T00:00:02+00:00","complete":false}\n'
    )
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = [event async for event in adapter.tail(handle)]

    assert [e.payload.get("complete") for e in events] == [True, False, False]
    assert events[0].payload["done_marker"] == ClaudeloopLocalDescriptors.QWENLOOP.done_marker
    assert "done_marker" not in events[1].payload
    # An explicit completion key is never overwritten by the event's name.
    assert "done_marker" not in events[2].payload


async def test_tail_never_overwrites_an_explicit_complete_key(tmp_path: Path) -> None:
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    run_dir = tmp_path / "test-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    (run_dir / "events.jsonl").write_text(
        '{"event_type":"finished","ts":"2026-01-01T00:00:00+00:00",'
        '"payload":{"complete":false,"success":true}}\n'
        '{"event_type":"finished","ts":"2026-01-01T00:00:01+00:00",'
        '"payload":{"reason":"no completion field at all"}}\n'
    )
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = [event async for event in adapter.tail(handle)]

    assert events[0].payload["complete"] is False
    assert "complete" not in events[1].payload


def test_isolate_python_env_strips_the_orchestrator_venv() -> None:
    """Engine sessions inheriting vibey's env pip-installed INTO vibey's
    own venv, twice, live -- shadowing modules for every later gate run."""
    from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter

    env = {
        "VIRTUAL_ENV": "/repo/.venv",
        "VIRTUAL_ENV_PROMPT": "vibey",
        "PYTHONPATH": "/repo/src",
        "PYTHONHOME": "/somewhere",
        "PATH": "/repo/.venv/bin:/usr/local/bin:/repo/.venv:/usr/bin",
        "HOME": "/Users/dev",
        "ANTHROPIC_API_KEY": "sk-test",
    }

    isolated = LoopProcessAdapter.isolate_python_env(env, venv_prefixes=("/repo/.venv", None))

    for stripped in ("VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT", "PYTHONPATH", "PYTHONHOME"):
        assert stripped not in isolated
    assert isolated["PATH"] == "/usr/local/bin:/usr/bin"
    # Everything the engine actually needs passes through untouched.
    assert isolated["HOME"] == "/Users/dev"
    assert isolated["ANTHROPIC_API_KEY"] == "sk-test"
    # The input mapping is never mutated.
    assert env["VIRTUAL_ENV"] == "/repo/.venv"


def test_isolate_python_env_handles_missing_path_and_no_prefixes() -> None:
    from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter

    no_path = LoopProcessAdapter.isolate_python_env({"VIRTUAL_ENV": "/v"}, venv_prefixes=("/v",))
    assert "PATH" not in no_path

    no_prefixes = LoopProcessAdapter.isolate_python_env(
        {"PATH": "/v/bin:/usr/bin"}, venv_prefixes=(None,)
    )
    assert no_prefixes["PATH"] == "/v/bin:/usr/bin"

    # A PATH entry that merely shares the prefix STRING is not under the
    # venv directory and must survive.
    lookalike = LoopProcessAdapter.isolate_python_env(
        {"PATH": "/repo/.venv-tools/bin:/repo/.venv/bin"}, venv_prefixes=("/repo/.venv",)
    )
    assert lookalike["PATH"] == "/repo/.venv-tools/bin"


async def test_start_spawns_the_engine_with_an_isolated_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    import shutil
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    captured: dict[str, object] = {}

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured["argv"] = argv
        captured.update(kwargs)
        process = AsyncMock()
        process.pid = 4242
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda _: "/orchestrator/.venv/bin/claudeloop")
    monkeypatch.setenv("VIRTUAL_ENV", "/orchestrator/.venv")

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="do the thing",
        effort=Effort.LOW,
        isolation=IsolationLevel.WORKTREE,
    )
    handle = await adapter.start(spec)
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    env = captured["env"]
    assert isinstance(env, dict)
    assert "VIRTUAL_ENV" not in env
    assert "/orchestrator/.venv" not in env.get("PATH", "")
    assert captured["argv"][0] == "/orchestrator/.venv/bin/claudeloop"


async def test_start_keeps_the_binary_name_when_it_is_not_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    import shutil
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    captured: dict[str, object] = {}

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured["argv"] = argv
        captured.update(kwargs)
        process = AsyncMock()
        process.pid = 4244
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda _: None)

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    handle = await adapter.start(
        RunSpec(
            run_id=uuid4(),
            worktree_path=tmp_path,
            prompt="do the thing",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )
    )
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    assert captured["argv"][0] == ClaudeloopLocalDescriptors.CLAUDELOOP.binary


async def test_tail_reads_codexloop_flat_events_keyed_by_type(tmp_path: Path) -> None:
    """codexloop passes the wrapped codex CLI's stream through nearly
    verbatim: the key is "type", not "event_type", and fields sit at the
    top level with no payload envelope. Accepting only event_type/kind
    dropped every codexloop event as "event_missing_type", which made its
    whole LOOP_EVENT_MAP entry unreachable."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CODEXLOOP)
    run_dir = tmp_path / "cx-run"
    run_dir.mkdir(parents=True)
    handle = _make_handle(run_dir)

    (run_dir / "events.jsonl").write_text(
        '{"type":"thread.started","thread_id":"t-1"}\n'
        '{"type":"run.verdict","success":true,"complete":true,'
        '"done_marker":"CODEXLOOP_TASK_FULLY_COMPLETE"}\n'
    )
    (run_dir / "meta.json").write_text('{"status":"finished"}')

    events = [event async for event in adapter.tail(handle)]

    assert [e.kind for e in events] == ["SessionSeeded", "VerdictRendered"]
    # A flat event is its own payload: dropping the non-"payload" fields
    # would discard exactly what every consumer downstream reads.
    assert events[0].payload["thread_id"] == "t-1"
    assert events[1].payload["done_marker"] == "CODEXLOOP_TASK_FULLY_COMPLETE"
    assert events[1].payload["complete"] is True


# ── the per-engine environment overlay and doctor arguments (ADR-0038) ────────


async def test_start_layers_the_env_overlay_over_the_isolated_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The overlay is how qwenloop learns the one local endpoint. It lands after the
    orchestrator's venv is stripped, so it cannot bring that venv back, and it wins over
    an inherited value of the same name."""
    import asyncio
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    captured: dict[str, object] = {}

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured.update(kwargs)
        process = AsyncMock()
        process.pid = 4243
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setenv("VIRTUAL_ENV", "/orchestrator/.venv")
    monkeypatch.setenv("QWENLOOP_MODEL", "inherited")

    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.QWENLOOP,
        env_overlay={"QWENLOOP_BASE_URL": "http://127.0.0.1:11434/v1", "QWENLOOP_MODEL": "q"},
    )
    handle = await adapter.start(
        RunSpec(
            run_id=uuid4(),
            worktree_path=tmp_path,
            prompt="do the thing",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )
    )
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    env = captured["env"]
    assert isinstance(env, dict)
    assert env["QWENLOOP_BASE_URL"] == "http://127.0.0.1:11434/v1"
    assert env["QWENLOOP_MODEL"] == "q"
    assert "VIRTUAL_ENV" not in env


def _recording_binary(tmp_path: Path, name: str) -> tuple[Path, Path]:
    """A fake engine whose `doctor` writes its arguments and one env var to a file."""
    record = tmp_path / f"{name}.record"
    bin_dir = _make_fake_binary(
        tmp_path,
        name,
        f'if [ "$1" = "--version" ]; then echo "{name} 0.8.0"; '
        f'else echo "$@|${{QWENLOOP_BASE_URL:-unset}}" > "{record}"; fi',
    )
    return bin_dir, record


async def test_preflight_passes_the_descriptors_doctor_args_and_the_overlay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """claudeloop-local's doctor must probe the local backend its profile names, not
    the Anthropic login a profile never uses -- so `--profile <name>` reaches doctor --
    and qwenloop's doctor must see the endpoint the run will use."""
    from dataclasses import replace

    bin_dir, record = _recording_binary(tmp_path, "fakeloop")
    monkeypatch.setenv("PATH", f"{bin_dir}:{__import__('os').environ['PATH']}")
    descriptor = replace(
        ClaudeloopLocalDescriptors.CLAUDELOOP, binary="fakeloop", doctor_args=("--profile", "local")
    )

    result = await LoopProcessAdapter(
        descriptor=descriptor, env_overlay={"QWENLOOP_BASE_URL": "http://h:1/v1"}
    ).preflight()

    assert result.installed and result.auth_ok and result.version == "0.8.0"
    assert record.read_text().strip() == "doctor --profile local|http://h:1/v1"


async def test_preflight_without_an_overlay_adds_nothing_to_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    bin_dir, record = _recording_binary(tmp_path, "plainloop")
    monkeypatch.setenv("PATH", f"{bin_dir}:{__import__('os').environ['PATH']}")
    monkeypatch.delenv("QWENLOOP_BASE_URL", raising=False)

    await LoopProcessAdapter(
        descriptor=replace(ClaudeloopLocalDescriptors.CLAUDELOOP, binary="plainloop")
    ).preflight()

    assert record.read_text().strip() == "doctor|unset"


async def test_preflight_uses_the_resolved_binary_and_isolated_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preflight must probe the same executable and environment as a real run."""
    import os

    record = tmp_path / "preflight.record"
    bin_dir = _make_fake_binary(
        tmp_path,
        "isolatedloop",
        f'if [ "$1" = "--version" ]; then '
        f'printf "isolatedloop %s %s 1.0.0\\n" "${{VIRTUAL_ENV:-unset}}" "${{ENGINE_BACKEND:-unset}}" > "{record}"; '
        f'printf "isolatedloop 1.0.0\\n"; '
        f'elif [ "$1" = "doctor" ]; then '
        f'printf "doctor|%s|%s\\n" "${{VIRTUAL_ENV:-unset}}" "${{ENGINE_BACKEND:-unset}}" >> "{record}"; exit 1; fi',
    )
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("VIRTUAL_ENV", "/orchestrator/.venv")
    monkeypatch.setenv("ENGINE_BACKEND", "inherited")

    result = await LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP.__class__(
            engine_id=EngineId.CLAUDELOOP,
            binary="isolatedloop",
            min_version="0.1.0",
            state_dir=".test",
            done_marker="TEST_DONE",
            auth_env=("TEST_KEY",),
            capabilities=frozenset(),
            effort_projection=ClaudeloopLocalDescriptors.CLAUDELOOP.effort_projection,
            session_verb="sessions",
            isolation_flags=ClaudeloopLocalDescriptors.CLAUDELOOP.isolation_flags,
            cost_per_mtok_in=1.0,
            cost_per_mtok_out=5.0,
            context_window=100_000,
        ),
        env_overlay={"ENGINE_BACKEND": "overlay"},
    ).preflight()

    assert result.version == "1.0.0"
    assert result.auth_ok is False
    assert record.read_text().splitlines() == [
        "isolatedloop unset overlay 1.0.0",
        "doctor|unset|overlay",
    ]


def test_claudeloop_local_classifies_through_claudeloops_own_vocabulary() -> None:
    from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.claudeloop_local())

    assert isinstance(adapter.classify({"capacity": "BackendMisconfigured"}), AuthenticationFailed)
    assert adapter.attribute(78, "") is FailureClass.ENGINE


# ── bounded reaping of preflight probes, and the spawn's venv guard (#283) ────


def _loop_descriptor(binary: str):  # type: ignore[no-untyped-def]
    from dataclasses import replace

    return replace(
        ClaudeloopLocalDescriptors.CLAUDELOOP,
        binary=binary,
        auth_env=("ENGINE_TEST_REAP_MISSING_KEY",),
    )


async def test_a_timed_out_doctor_dies_with_its_whole_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kill used to reach only the probe. Its background `sleep` then held the
    output pipes, and the unbounded wait after the kill waited on the sleep. The probe
    now leads a group of its own, and the whole group dies."""
    import asyncio
    import os

    from structlog.testing import capture_logs

    from tests.infrastructure.process.escapes import background_script, dead_within, read_pids

    pidfile = tmp_path / "background.pid"
    bin_dir = _make_fake_binary(
        tmp_path,
        "reaploop",
        f'if [ "$1" = "--version" ]; then echo "reaploop 1.0.0"; exit 0; fi\n'
        f"{background_script(pidfile)}",
    )
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("ENGINE_TEST_REAP_MISSING_KEY", raising=False)
    adapter = LoopProcessAdapter(descriptor=_loop_descriptor("reaploop"), doctor_timeout=1.0)
    loop = asyncio.get_running_loop()

    started = loop.time()
    with capture_logs() as logs:
        result = await adapter.preflight()

    assert loop.time() - started < 10
    assert result.version == "1.0.0"
    assert result.auth_ok is False
    (background,) = await read_pids(pidfile)
    assert await dead_within(background, seconds=5)
    assert not [entry for entry in logs if entry["event"] == "engine_process_not_reaped"]


@pytest.mark.skipif(
    not WAIT_HOLDS_THE_PIPES, reason="wait() ignores held pipes on this interpreter"
)
async def test_a_doctor_whose_escaped_child_holds_the_pipes_is_abandoned_after_the_grace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No group kill reaches a child that left the group, and on CPython 3.12 the wait
    after the kill does not return while it holds the pipes. Preflight gives up after
    `kill_grace_seconds`, logs which engine's probe it left, and carries on."""
    import asyncio
    import os
    import shlex
    import sys

    from structlog.testing import capture_logs

    from tests.infrastructure.process.escapes import ESCAPE, dead_within, read_pids, release

    script, pidfile = tmp_path / "escape.py", tmp_path / "escape.pids"
    script.write_text(ESCAPE)
    command = shlex.join([sys.executable, str(script), str(pidfile), "linger"])
    bin_dir = _make_fake_binary(
        tmp_path,
        "escapeloop",
        f'if [ "$1" = "--version" ]; then echo "escapeloop 1.0.0"; exit 0; fi\nexec {command}',
    )
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("ENGINE_TEST_REAP_MISSING_KEY", raising=False)
    adapter = LoopProcessAdapter(
        descriptor=_loop_descriptor("escapeloop"), doctor_timeout=1.0, kill_grace_seconds=0.2
    )
    loop = asyncio.get_running_loop()

    started = loop.time()
    with capture_logs() as logs:
        result = await adapter.preflight()
    escaped, doctor = await read_pids(pidfile)
    try:
        assert loop.time() - started < 10
        assert result.auth_ok is False
        (warning,) = [entry for entry in logs if entry["event"] == "engine_process_not_reaped"]
        assert warning["pid"] == doctor
        assert warning["engine"] == "claudeloop"
        assert warning["kill_grace_seconds"] == 0.2
        assert await dead_within(doctor, seconds=5)
    finally:
        await release(escaped)


_SYSTEM_PATH = "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


async def _captured_start_kwargs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, object]:
    import asyncio
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    captured: dict[str, object] = {}

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured.update(kwargs)
        process = AsyncMock()
        process.pid = 4244
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    handle = await LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP).start(
        RunSpec(
            run_id=uuid4(),
            worktree_path=tmp_path,
            prompt="do the thing",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )
    )
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)
    return captured


async def test_start_on_a_system_python_keeps_usr_bin_on_the_engines_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outside a venv, sys.prefix is `/usr`. Passing it as a venv prefix stripped
    /usr/bin and /usr/local/bin -- git, sh, the engine CLIs -- from every session."""
    import sys

    monkeypatch.setattr(sys, "prefix", "/usr")
    monkeypatch.setattr(sys, "base_prefix", "/usr")
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.setenv("PATH", _SYSTEM_PATH)

    captured = await _captured_start_kwargs(tmp_path, monkeypatch)

    env = captured["env"]
    assert isinstance(env, dict)
    assert env["PATH"] == _SYSTEM_PATH
    # The engine run leads its own group, so stop() and a worker shutting down can end
    # everything it started (the probes always did).
    assert captured["start_new_session"] is True


async def test_start_from_a_venv_interpreter_strips_that_venv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    monkeypatch.setattr(sys, "prefix", "/orchestrator/.venv")
    monkeypatch.setattr(sys, "base_prefix", "/usr")
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.setenv("PATH", f"/orchestrator/.venv/bin:{_SYSTEM_PATH}")

    captured = await _captured_start_kwargs(tmp_path, monkeypatch)

    env = captured["env"]
    assert isinstance(env, dict)
    assert env["PATH"] == _SYSTEM_PATH


# ── the engine environment is allow-listed, never copied (engine-env fix) ─────────
#
# Every engine session used to receive a copy of the worker's environment with only the
# Python variables removed, so `VIBEY_PG_URL` -- the queue and ledger DSN -- reached
# processes that run model-chosen shell commands unattended. With it, a session could
# UPDATE or DELETE queue rows directly and nothing would record it.

_WORKER_SECRETS = {
    "VIBEY_PG_URL": "postgresql://vibey:secret@db/vibey",
    "VIBEY_SECRETS_TOKEN": "openbao-secret",
    "PGPASSWORD": "secret",
    "DATABASE_URL": "postgresql://app:secret@db/app",
    "GH_TOKEN": "ghp_secret",
    "GITHUB_TOKEN": "ghs_secret",
    "AWS_SECRET_ACCESS_KEY": "aws-secret",
    "AZURE_CLIENT_SECRET": "azure-secret",
    "GOOGLE_APPLICATION_CREDENTIALS": "/keys/sa.json",
}


def _worker_with_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in _WORKER_SECRETS.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize(
    "descriptor",
    ClaudeloopLocalDescriptors.all_descriptors(),
    ids=lambda d: d.engine_id.value,
)
async def test_every_spawn_of_every_engine_goes_through_the_one_builder(
    descriptor: object, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run, the `--version` probe, the `doctor` probe and the `--help` fetch each get
    exactly what the engine's environment policy builds -- never the worker's copy."""
    import asyncio
    import shutil
    import subprocess
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
    from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter

    assert isinstance(descriptor, EngineDescriptor)
    _worker_with_secrets(monkeypatch)
    captured: list[dict[str, str]] = []

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured.append(kwargs["env"])
        process = AsyncMock()
        process.pid = 4244
        process.returncode = 0
        process.communicate = AsyncMock(return_value=(b"engine 9.9.9", b""))
        return process

    fake_binary = str(tmp_path / f"{descriptor.binary}-{descriptor.engine_id.value}")
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda _: fake_binary)
    LoopProcessAdapter._help_text_cache.pop(fake_binary, None)
    adapter = LoopProcessAdapter(descriptor=descriptor, env_overlay={"QWENLOOP_MODEL": "q"})

    handle = await adapter.start(
        RunSpec(
            run_id=uuid4(),
            worktree_path=tmp_path,
            prompt="do the thing",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )
    )
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)
    files = LoopProcessAdapter._diagnostic_files.pop(handle.run_id)
    for f in files:
        f.close()
    await adapter.preflight()
    completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="usage", stderr="")
    with patch("subprocess.run", return_value=completed) as run:
        assert adapter.help_text == "usage"
    LoopProcessAdapter._help_text_cache.pop(fake_binary, None)

    expected = adapter.environment.environment(
        descriptor, overlay={"QWENLOOP_MODEL": "q"}, python_env=adapter.python_env
    ).build()
    assert len(captured) == 3  # run, --version, doctor
    # The run alone is also told its web access: this one says nothing, so it has none
    # (SP-LOOPS Phase 6). The probes are not sessions and are told nothing.
    assert captured == [{**expected, "VIBEY_WEB_STATE": "none:not-given"}, expected, expected]
    help_env = run.call_args.kwargs["env"]
    assert help_env == {**expected, "COLUMNS": "250", "LINES": "50", "NO_COLOR": "1"}
    for env in (*captured, help_env):
        for name in _WORKER_SECRETS:
            assert name not in env


async def test_a_real_engine_process_never_sees_the_queue_dsn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end: a fake engine binary records the NAMES of every variable it was
    started with (never the values, so a failure cannot print a secret), and the
    worker's DSN and credentials are not among them."""
    import asyncio
    import os
    from dataclasses import replace

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    record = tmp_path / "env.names"
    bin_dir = _make_fake_binary(
        tmp_path,
        "envprobeloop",
        f'env | cut -d= -f1 | sort > "{record}.tmp"; mv "{record}.tmp" "{record}"',
    )
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    _worker_with_secrets(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "the engine's own credential")

    adapter = LoopProcessAdapter(
        descriptor=replace(ClaudeloopLocalDescriptors.CLAUDELOOP, binary="envprobeloop")
    )
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    handle = await adapter.start(
        RunSpec(
            run_id=uuid4(),
            worktree_path=worktree,
            prompt="print your environment",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )
    )
    process = LoopProcessAdapter._active_processes.pop(handle.run_id)
    await asyncio.wait_for(process.wait(), timeout=10.0)
    for f in LoopProcessAdapter._diagnostic_files.pop(handle.run_id):
        f.close()

    names = set(record.read_text().split())
    assert "PATH" in names
    assert "ANTHROPIC_API_KEY" in names
    leaked = names & set(_WORKER_SECRETS)
    assert leaked == set(), f"leaked into the engine session: {sorted(leaked)}"
    # The one `VIBEY_*` name is the worker's own word on the run's web access (Phase 6).
    assert {name for name in names if name.startswith("VIBEY_")} == {"VIBEY_WEB_STATE"}


# ── a forbidden declaration fails when the adapter is built, not on first spawn ──
#
# A descriptor's `env_passthrough` and the adapter's overlay were checked against the
# forbidden rule only when a process was about to be spawned -- the first BUILD
# session, possibly hours into a run. They are checked when the adapter is built now,
# and so again whenever a project's policy is applied to it (`dataclasses.replace`).


@pytest.mark.parametrize("entry", ["VIBEY_PG_URL", "PGPASSWORD", "PG*", "APP_DATABASE_URL"])
def test_a_descriptor_that_passes_through_a_forbidden_name_is_refused_when_built(
    entry: str,
) -> None:
    from dataclasses import replace

    descriptor = replace(
        ClaudeloopLocalDescriptors.CLAUDELOOP,
        env_passthrough=(*ClaudeloopLocalDescriptors.CLAUDELOOP.env_passthrough, entry),
    )

    with pytest.raises(ValueError, match="can never be passed"):
        LoopProcessAdapter(descriptor=descriptor)


def test_an_overlay_carrying_a_forbidden_name_is_refused_when_built() -> None:
    with pytest.raises(ValueError, match="VIBEY_OLLAMA_URL can never be passed"):
        LoopProcessAdapter(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, env_overlay={"VIBEY_OLLAMA_URL": "x"}
        )


def test_applying_a_project_policy_rechecks_the_descriptor() -> None:
    from dataclasses import replace

    from vibey.infrastructure.engine.services.engine_environment_policy import (
        EngineEnvironmentPolicy,
    )

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    applied = EngineEnvironmentPolicy(allow=("JAVA_HOME",)).applied_to(adapter)
    assert isinstance(applied, LoopProcessAdapter)
    assert applied.environment.allow_list(ClaudeloopLocalDescriptors.CLAUDELOOP).admits("JAVA_HOME")
    with pytest.raises(ValueError, match="can never be passed"):
        replace(
            applied,
            descriptor=replace(ClaudeloopLocalDescriptors.CLAUDELOOP, env_passthrough=("VIBEY_*",)),
        )


async def test_shutdown_ends_a_session_from_another_event_loop_without_crashing(
    tmp_path: Path,
) -> None:
    """CI 2026-10-01: a session registered under another event loop made the worker's
    shutdown await a Future attached to a different loop, and the worker exited 1. The
    registry is process-wide, so shutdown kills such a group without awaiting it."""
    import asyncio
    import subprocess
    import threading

    started: dict[str, object] = {}

    def spawn_in_another_loop() -> None:
        async def spawn() -> None:
            process = await asyncio.create_subprocess_exec(
                "/bin/sh",
                "-c",
                "sleep 60",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            started["process"] = process

        asyncio.run(spawn())

    thread = threading.Thread(target=spawn_in_another_loop)
    thread.start()
    thread.join()
    process = started["process"]
    run_id = uuid4()
    LoopProcessAdapter._active_processes[run_id] = process  # type: ignore[assignment]

    ended = await LoopProcessAdapter.end_active_sessions()

    assert ended == 1
    assert run_id not in LoopProcessAdapter._active_processes
    # Its loop is closed, so nothing reaps it (on Linux the child watcher went with the
    # loop): it may linger as a zombie, which `kill(pid, 0)` still finds. This test process
    # is its parent, so reap it here; being reapable at all proves the group was killed.
    pid = process.pid  # type: ignore[attr-defined]
    deadline = asyncio.get_running_loop().time() + 5.0
    while True:
        try:
            reaped, status = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            break  # already reaped
        if reaped == pid:
            assert os.WIFSIGNALED(status)
            break
        assert asyncio.get_running_loop().time() < deadline, "the group was not killed"
        await asyncio.sleep(0.05)


async def test_shutdown_skips_an_entry_with_no_process_and_reports_it() -> None:
    from types import SimpleNamespace

    from structlog.testing import capture_logs

    run_id = uuid4()
    LoopProcessAdapter._active_processes[run_id] = SimpleNamespace(returncode=None)  # type: ignore[assignment]

    with capture_logs() as logs:
        ended = await LoopProcessAdapter.end_active_sessions()

    assert ended == 0
    assert run_id not in LoopProcessAdapter._active_processes
    assert [log["event"] for log in logs] == ["engine_session_unreapable"]


async def test_a_reap_that_fails_is_reported_and_the_others_still_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from structlog.testing import capture_logs

    from vibey.infrastructure.engine.services.process_reaper import ProcessReaper

    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    process, _child = await _session(adapter, tmp_path, "wait")
    LoopProcessAdapter._active_processes[uuid4()] = process

    async def refuse(self, process):  # type: ignore[no-untyped-def]
        raise OSError("the reap refused")

    monkeypatch.setattr(ProcessReaper, "kill_and_reap", refuse)

    with capture_logs() as logs:
        ended = await LoopProcessAdapter.end_active_sessions()

    assert ended == 0
    assert [log["event"] for log in logs] == ["engine_session_end_failed"]
    assert "the reap refused" in str(logs[0]["error"])
    import contextlib
    import os
    import signal

    # The SIGTERM above already ended the shell; what may be left is a zombie-only group,
    # which macOS refuses to signal (EPERM) -- the case the reaper tolerates too.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)
    await process.wait()


def _fake_spawn(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import shutil
    from unittest.mock import AsyncMock

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        process = AsyncMock()
        process.pid = 4242
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda _: "/bin/claudeloop")


class _RecordingSessionLog:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def started(self, **fields: object) -> None:
        self.calls.append(fields)


async def test_start_tells_the_session_log_where_the_run_writes_its_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    _fake_spawn(monkeypatch)
    sessions = _RecordingSessionLog()
    worktree = tmp_path / "ws"
    worktree.mkdir()
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, session_log=sessions
    )
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=worktree,
        prompt="p",
        effort=Effort.LOW,
        isolation=IsolationLevel.WORKTREE,
    )

    handle = await adapter.start(spec)
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    assert sessions.calls == [
        {
            "engine": "claudeloop",
            "run_id": str(spec.run_id),
            "events_path": worktree
            / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir
            / "runs"
            / str(spec.run_id)
            / "events.jsonl",
            "work_item": "ws",
        }
    ]


async def test_the_default_session_log_writes_to_the_wire_log_only_when_it_is_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.services.wire_log import WireLog

    _fake_spawn(monkeypatch)
    wire = tmp_path / "wire.jsonl"

    def spec_for(name: str) -> RunSpec:
        worktree = tmp_path / name
        worktree.mkdir()
        return RunSpec(
            run_id=uuid4(),
            worktree_path=worktree,
            prompt="p",
            effort=Effort.LOW,
            isolation=IsolationLevel.WORKTREE,
        )

    monkeypatch.delenv(WireLog.WIRE_LOG_ENV, raising=False)
    off = await LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP).start(
        spec_for("off")
    )
    assert not wire.exists()

    monkeypatch.setenv(WireLog.WIRE_LOG_ENV, str(wire))
    on = await LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP).start(
        spec_for("on")
    )
    for handle in (off, on):
        LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    (line,) = wire.read_text().splitlines()
    record = json.loads(line)
    assert record["kind"] == "session" and record["work_item"] == "on"
    assert record["run_id"] == str(on.run_id)


# SP-LOOPS Phase 6, Task 5: the run's own web access reaches the run, and only the run.

_SEARCH_WORKER = {
    "VIBEY_SEARXNG_URL": "http://127.0.0.1:8080",
    "WEBSEARCH_PROVIDER": "searxng",
    "WEBSEARCH_SEARXNG_URL": "http://127.0.0.1:8080",
    "WEBSEARCH_COMMAND": "/old/vibey",
    "VIBEY_BRAVE_API_KEY": "fake-brave-1",
    "WEBSEARCH_BRAVE_API_KEY": "fake-brave-2",
    "BRAVE_SEARCH_API_KEY": "fake-brave-3",
    "VIBEY_HUB_URL": "http://127.0.0.1:1",
    "VIBEY_WEB_TOKEN_FILE": "/the/workers/own",
}


def _capturing_spawn(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    import asyncio
    import shutil
    from unittest.mock import AsyncMock

    spawns: list[dict[str, object]] = []

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        spawns.append({"argv": argv, **kwargs})
        process = AsyncMock()
        process.pid = 4243
        process.returncode = 0
        process.communicate.return_value = (b"claudeloop 9.9.9", b"")
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda _: "/bin/claudeloop")
    for name, value in _SEARCH_WORKER.items():
        monkeypatch.setenv(name, value)
    return spawns


def _web_spec(tmp_path: Path, web: object):  # type: ignore[no-untyped-def]
    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    return RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="do the thing",
        effort=Effort.LOW,
        isolation=IsolationLevel.WORKTREE,
        web=web,  # type: ignore[arg-type]
    )


def _no_search_backend(env: dict[str, str]) -> None:
    assert not [
        name
        for name in env
        if name.startswith("WEBSEARCH_") or "SEARXNG" in name or "BRAVE" in name
    ]
    assert not [value for value in env.values() if value.startswith("fake-brave")]


@pytest.mark.parametrize(
    "descriptor",
    [ClaudeloopLocalDescriptors.CLAUDELOOP, ClaudeloopLocalDescriptors.QWENLOOP],
    ids=lambda d: d.binary,
)
async def test_a_run_with_its_own_grant_gets_the_hub_and_its_token_file_and_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, descriptor: EngineDescriptor
) -> None:
    from vibey.application.engine.contracts.run_web_access import RunWebAccess
    from vibey.application.engine.contracts.session_grant import SessionGrant
    from vibey.domain.engine.services.session_principal import SessionPrincipal
    from vibey.infrastructure.engine.services.engine_environment_policy import (
        EngineEnvironmentPolicy,
    )

    spawns = _capturing_spawn(monkeypatch)
    run = uuid4()
    grant = SessionGrant(
        token_file=tmp_path / "run-folder" / "web-token",
        principal=SessionPrincipal(name=f"session:{run}", run_id=run, expires_at=9e9),
        digest="c" * 64,
    )
    web = RunWebAccess("hub", hub_url="http://127.0.0.1:28100", grant=grant)
    adapter = LoopProcessAdapter(
        descriptor=descriptor,
        environment=EngineEnvironmentPolicy().with_vibey_command("/opt/v/bin/vibey"),
    )
    spec = _web_spec(tmp_path, web)

    handle = await adapter.start(spec)
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    env = spawns[-1]["env"]
    assert isinstance(env, dict)
    assert env["VIBEY_HUB_URL"] == "http://127.0.0.1:28100"
    assert env["VIBEY_WEB_TOKEN_FILE"] == str(tmp_path / "run-folder" / "web-token")
    assert "VIBEY_WEB_STATE" not in env
    _no_search_backend(env)
    plan = (tmp_path / ".vibey" / "plans" / f"{spec.run_id}.md").read_text()
    assert "`/opt/v/bin/vibey search" in plan

    # A probe is not the run: it is given no web access at all.
    await adapter.preflight()
    for probe in spawns[1:]:
        probe_env = probe["env"]
        assert isinstance(probe_env, dict)
        assert not {"VIBEY_HUB_URL", "VIBEY_WEB_TOKEN_FILE", "VIBEY_WEB_STATE"} & set(probe_env)
        _no_search_backend(probe_env)


async def test_a_run_with_no_hub_is_marked_none_and_its_plan_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.application.engine.contracts.run_web_access import RunWebAccess
    from vibey.domain.engine.models.session_web_state import SessionWebState

    spawns = _capturing_spawn(monkeypatch)
    spec = _web_spec(tmp_path, RunWebAccess("none", reason=SessionWebState.NO_HUB))

    handle = await LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.QWENLOOP).start(spec)
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    env = spawns[-1]["env"]
    assert isinstance(env, dict)
    assert env["VIBEY_WEB_STATE"] == "none:no-hub"
    assert not {"VIBEY_HUB_URL", "VIBEY_WEB_TOKEN_FILE"} & set(env)
    _no_search_backend(env)
    plan = (tmp_path / ".vibey" / "plans" / f"{spec.run_id}.md").read_text()
    assert "no hub is running; start one with `vibey serve`" in plan
    assert not list((tmp_path).rglob("web-token"))


async def test_a_run_that_says_nothing_is_marked_none_and_its_plan_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spawns = _capturing_spawn(monkeypatch)
    spec = _web_spec(tmp_path, None)

    handle = await LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CODEXLOOP).start(spec)
    LoopProcessAdapter._active_processes.pop(handle.run_id, None)

    env = spawns[-1]["env"]
    assert isinstance(env, dict)
    assert env["VIBEY_WEB_STATE"] == "none:not-given"
    _no_search_backend(env)
    plan = (tmp_path / ".vibey" / "plans" / f"{spec.run_id}.md").read_text()
    assert "Web access" not in plan


class _RecordingLauncher:
    level = IsolationLevel.CONTAINER

    def __init__(self) -> None:
        self.wrapped: list[tuple[list[str], str, Path, dict[str, str]]] = []
        self.killed: list[str] = []

    async def wrap(self, argv, *, run_id, worktree, env):  # type: ignore[no-untyped-def]
        self.wrapped.append((list(argv), run_id, worktree, dict(env)))
        return ["docker", "run", "--rm", "img", *argv]

    async def kill(self, run_id: str) -> None:
        self.killed.append(run_id)


async def test_a_launcher_runs_the_session_in_a_container_and_removes_it_on_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    import shutil
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    captured: dict[str, object] = {}

    async def fake_exec(*argv, **kwargs):  # type: ignore[no-untyped-def]
        captured["argv"] = argv
        process = AsyncMock()
        process.pid = 77
        process.returncode = None
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    launcher = _RecordingLauncher()
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=launcher
    )
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="p",
        effort=Effort.LOW,
        isolation=IsolationLevel.CONTAINER,
    )
    handle = await adapter.start(spec)
    argv, run_id, worktree, env = launcher.wrapped[0]
    assert (run_id, worktree) == (str(spec.run_id), tmp_path)
    assert argv[0] == "claudeloop" and "PATH" in env
    assert captured["argv"][:2] == ("/bin/docker", "run")
    (handle.run_dir).mkdir(parents=True, exist_ok=True)
    (handle.run_dir / "stop-summary.md").write_text("done")
    monkeypatch.setattr(LoopProcessAdapter, "_end_session", AsyncMock())
    await adapter.stop(handle)
    assert launcher.killed == [str(spec.run_id)]


async def test_a_spawn_that_fails_after_the_launcher_wrapped_removes_what_it_started(
    monkeypatch, tmp_path
) -> None:  # type: ignore[no-untyped-def]
    import asyncio
    import shutil

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.models.process_error import ProcessError

    async def refuses(*argv, **kwargs):  # type: ignore[no-untyped-def]
        raise OSError("no such file")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", refuses)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    launcher = _RecordingLauncher()
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=launcher
    )
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="p",
        effort=Effort.LOW,
        isolation=IsolationLevel.CONTAINER,
    )
    with pytest.raises(ProcessError, match="Failed to spawn"):
        await adapter.start(spec)
    assert launcher.killed == [str(spec.run_id)]


async def test_a_launcher_that_cannot_kill_does_not_hide_the_spawn_failure(
    monkeypatch, tmp_path
) -> None:  # type: ignore[no-untyped-def]
    import asyncio
    import shutil

    from vibey.application.engine.contracts.run_spec import RunSpec
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.isolation_level import IsolationLevel
    from vibey.infrastructure.engine.models.process_error import ProcessError

    async def refuses(*argv, **kwargs):  # type: ignore[no-untyped-def]
        raise OSError("no such file")

    class Broken(_RecordingLauncher):
        async def kill(self, run_id: str) -> None:
            raise RuntimeError("daemon down")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", refuses)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=Broken()
    )
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="p",
        effort=Effort.LOW,
        isolation=IsolationLevel.CONTAINER,
    )
    with pytest.raises(ProcessError, match="Failed to spawn"):
        await adapter.start(spec)


def test_the_waits_for_a_runs_files_default_to_their_documented_budgets() -> None:
    """Shortening them for a test must not have moved what production waits."""
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    assert adapter.events_wait_seconds == 10.0
    assert adapter.stop_summary_wait_seconds == 30.0
