# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A container session shapes every file in its worktree, so the host must not follow a link
it plants. Each test points a link at a host file holding SECRET and asserts SECRET never comes
back, and that a file the host would have written is not written through the link."""

import asyncio
import json
import shutil
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from structlog.testing import capture_logs

from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.refusing_reads import RefusingReads

SECRET = "TOP-SECRET-HOST-FILE"


class _Launcher:
    level = IsolationLevel.CONTAINER

    async def wrap(self, argv, *, run_id, worktree, env):  # type: ignore[no-untyped-def]
        return list(argv)

    async def kill(self, run_id: str) -> None:
        return None


@pytest.fixture(autouse=True)
def _registry():  # type: ignore[no-untyped-def]
    LoopProcessAdapter._active_processes.clear()
    yield
    LoopProcessAdapter._active_processes.clear()


@pytest.fixture
def secret(tmp_path: Path) -> Path:
    path = tmp_path / "host" / "secret.txt"
    path.parent.mkdir()
    path.write_text(SECRET)
    return path


def _handle(tmp_path: Path) -> tuple[RunHandle, Path]:
    worktree = tmp_path / "wt"
    run_id = uuid4()
    run_dir = worktree / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir / "runs" / str(run_id)
    run_dir.mkdir(parents=True)
    return RunHandle(run_id=run_id, engine_id=EngineId.CLAUDELOOP, run_dir=run_dir, pid=None), (
        worktree
    )


def _container_adapter() -> LoopProcessAdapter:
    return LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=_Launcher()
    )


def test_container_isolation_guards_reads_and_worktree_isolation_does_not(
    tmp_path: Path,
) -> None:
    assert isinstance(_container_adapter()._files(tmp_path), RefusingReads)
    plain = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)._files(tmp_path)
    assert isinstance(plain, PlainFiles)
    assert not isinstance(plain, (RefusingReads, ContainedFiles))


async def test_a_symlinked_stop_summary_is_not_read(tmp_path: Path, secret: Path) -> None:
    handle, _ = _handle(tmp_path)
    (handle.run_dir / "stop-summary.md").symlink_to(secret)
    adapter = _container_adapter()
    module_sleep = AsyncMock()
    original = asyncio.sleep
    asyncio.sleep = module_sleep  # type: ignore[assignment]
    try:
        summary = await adapter.stop(handle)
    finally:
        asyncio.sleep = original  # type: ignore[assignment]
    assert SECRET not in summary.summary
    assert summary.complete is False


async def test_a_symlinked_snapshot_is_not_read(tmp_path: Path, secret: Path) -> None:
    handle, _ = _handle(tmp_path)
    secret.write_text(json.dumps({"schema_version": 9, "remaining_work": [SECRET]}))
    (handle.run_dir / "snapshots").mkdir()
    (handle.run_dir / "snapshots" / "latest.json").symlink_to(secret)
    assert await _container_adapter().snapshot(handle) is None


async def test_a_symlinked_meta_does_not_end_the_run(tmp_path: Path, secret: Path) -> None:
    handle, _ = _handle(tmp_path)
    secret.write_text(json.dumps({"status": "finished"}))
    (handle.run_dir / "meta.json").symlink_to(secret)
    (handle.run_dir / "events.jsonl").write_text("")
    adapter = _container_adapter()
    process = AsyncMock()
    process.returncode = 0  # exited, so the tail gives up after its grace instead of hanging
    LoopProcessAdapter._active_processes[handle.run_id] = process
    with capture_logs() as logs:
        events = [event async for event in adapter.tail(handle)]
    assert events == []
    assert any(entry["event"] == "session_file_untrusted" for entry in logs), logs


async def test_a_symlinked_events_file_is_never_followed(tmp_path: Path, secret: Path) -> None:
    handle, _ = _handle(tmp_path)
    secret.write_text(json.dumps({"event_type": "x", "data": SECRET}) + "\n")
    (handle.run_dir / "events.jsonl").symlink_to(secret)
    adapter = _container_adapter()
    original = asyncio.sleep

    async def quick(_: float) -> None:
        return None

    asyncio.sleep = quick  # type: ignore[assignment]
    try:
        events = [event async for event in adapter.tail(handle)]
    finally:
        asyncio.sleep = original  # type: ignore[assignment]
    assert events == [] and SECRET not in repr(events)


async def test_a_prompt_is_not_written_through_a_planted_inbox_link(
    tmp_path: Path, secret: Path
) -> None:
    handle, _ = _handle(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (handle.run_dir / "inbox").symlink_to(outside)
    with pytest.raises(OSError, match="link"):
        await _container_adapter().send_prompt(handle, "hello", now=True)
    assert list(outside.iterdir()) == []


async def test_a_plan_and_diagnostics_are_not_written_through_a_planted_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = tmp_path / "wt"
    outside = tmp_path / "outside"
    worktree.mkdir()
    outside.mkdir()
    (worktree / ".vibey").symlink_to(outside)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    spec = RunSpec(
        run_id=uuid4(),
        worktree_path=worktree,
        prompt="p",
        effort=Effort.LOW,
        isolation=IsolationLevel.CONTAINER,
    )
    with pytest.raises(OSError, match="link"):
        await _container_adapter().start(spec)
    assert list(outside.iterdir()) == []


async def test_an_ordinary_run_reads_its_own_files_through_the_guard(
    tmp_path: Path,
) -> None:
    handle, _ = _handle(tmp_path)
    (handle.run_dir / "snapshots").mkdir()
    (handle.run_dir / "snapshots" / "latest.json").write_text(
        json.dumps({"schema_version": 2, "session_id": "s", "remaining_work": ["x"]})
    )
    ref = await _container_adapter().snapshot(handle)
    assert ref is not None and ref.schema_version == 2


async def test_diagnostic_tail_reads_the_files_the_guard_opened(tmp_path: Path) -> None:
    worktree = tmp_path / "wt"
    worktree.mkdir()
    handle, _ = _handle(tmp_path)
    files = _container_adapter()._files(worktree)
    out = files.open_write(worktree / ".vibey" / "diagnostics" / f"{handle.run_id}.stdout")
    err = files.open_write(worktree / ".vibey" / "diagnostics" / f"{handle.run_id}.stderr")
    out.write("said")
    out.flush()
    err.write("boom")
    err.flush()
    LoopProcessAdapter._diagnostic_files[handle.run_id] = (out, err)
    try:
        tail = _container_adapter().diagnostic_tail(handle)
    finally:
        out.close()
        err.close()
    assert "[stderr] boom" in tail and "[stdout] said" in tail


def _spec(tmp_path: Path, isolation: IsolationLevel) -> RunSpec:
    return RunSpec(
        run_id=uuid4(),
        worktree_path=tmp_path,
        prompt="p",
        effort=Effort.LOW,
        isolation=isolation,
    )


def test_a_run_for_the_level_the_launcher_gives_is_accepted(tmp_path: Path) -> None:
    spec = _spec(tmp_path, IsolationLevel.CONTAINER)
    assert _container_adapter()._with_effective_isolation(spec) is spec


def test_a_run_for_any_other_level_is_refused_never_quietly_changed(tmp_path: Path) -> None:
    for level in (IsolationLevel.WORKTREE, IsolationLevel.VM):
        with pytest.raises(ValueError, match="refusing to run it"):
            _container_adapter()._with_effective_isolation(_spec(tmp_path, level))
    plain = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    for level in (IsolationLevel.CONTAINER, IsolationLevel.VM):
        with pytest.raises(ValueError, match="gives 'worktree'"):
            plain._with_effective_isolation(_spec(tmp_path, level))


def test_an_ordinary_worktree_run_is_untouched(tmp_path: Path) -> None:
    spec = _spec(tmp_path, IsolationLevel.WORKTREE)
    assert (
        LoopProcessAdapter(
            descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP
        )._with_effective_isolation(spec)
        is spec
    )


class _ProbeLauncher:
    """Wraps a probe into a real command that answers like the engine would."""

    level = IsolationLevel.CONTAINER

    def __init__(self, exit_code: int = 0) -> None:
        self.exit_code = exit_code
        self.wrapped: list[tuple[list[str], str, Path]] = []
        self.killed: list[str] = []

    async def wrap(self, argv, *, run_id, worktree, env):  # type: ignore[no-untyped-def]
        import sys

        self.wrapped.append((list(argv), run_id, worktree))
        code = f"import sys; print('claudeloop 9.9.9'); sys.exit({self.exit_code})"
        return [sys.executable, "-c", code]

    async def kill(self, run_id: str) -> None:
        self.killed.append(run_id)


async def test_the_probes_run_in_the_image_so_a_host_without_the_binary_is_not_a_failure() -> None:
    launcher = _ProbeLauncher()
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=launcher
    )
    result = await adapter.preflight()
    assert result.installed and result.version == "9.9.9" and result.auth_ok
    commands = [call[0] for call in launcher.wrapped]
    assert commands[0] == ["claudeloop", "--version"] and commands[1][:2] == [
        "claudeloop",
        "doctor",
    ]
    scratch = launcher.wrapped[0][2]
    assert not scratch.exists()  # the empty scratch worktree is removed
    assert launcher.killed == [call[1] for call in launcher.wrapped]
    assert all(call[1].startswith("preflight-") for call in launcher.wrapped)


async def test_a_failing_doctor_in_the_image_is_reported_not_raised() -> None:
    adapter = LoopProcessAdapter(
        descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP, launcher=_ProbeLauncher(exit_code=1)
    )
    result = await adapter.preflight()
    assert result.installed and not result.auth_ok
