# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DESIGN and DECOMPOSE in a container: the session is wrapped by the launcher, the host reads
what it left without following a planted link, and its container is removed however it ends."""

import asyncio
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from uuid import UUID

import pytest
from structlog.testing import capture_logs

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.async_subprocess_executor import AsyncSubprocessExecutor
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess
from vibey.infrastructure.engine.services.claude_loop_process_factory import (
    ClaudeLoopProcessFactory,
)
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.oci_container_executor import OciContainerExecutor

RUN_ID = "20260814T120000Z-abcd1234"


class Launcher:
    level = IsolationLevel.CONTAINER

    def __init__(self) -> None:
        self.wrapped: list[tuple[tuple[str, ...], str, Path, dict[str, str]]] = []
        self.killed: list[str] = []
        self.kill_raises = False

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        self.wrapped.append((tuple(argv), run_id, worktree, dict(env)))
        return ["runtime-client", "run", *argv]

    async def kill(self, run_id: str) -> None:
        self.killed.append(run_id)
        if self.kill_raises:
            raise OSError("daemon gone")


class Executor:
    def __init__(self, result: CommandResult | BaseException, worktree: Path) -> None:
        self.result, self.worktree = result, worktree
        self.calls: list[tuple[str, ...]] = []

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


def _environment() -> ChildEnvironmentInterface:
    return EngineEnvironmentPolicy().environment(ClaudeloopLocalDescriptors.CLAUDELOOP)


def _spec(tmp_path: Path, level: IsolationLevel = IsolationLevel.CONTAINER) -> RunSpec:
    return RunSpec(
        run_id=UUID("00000000-0000-0000-0000-000000000123"),
        worktree_path=tmp_path,
        prompt="# DESIGN\n",
        effort=Effort.STANDARD,
        isolation=level,
    )


def _events(tmp_path: Path, text: str = "answer") -> Path:
    events = tmp_path / ".claudeloop" / "runs" / RUN_ID / "events.jsonl"
    events.parent.mkdir(parents=True, exist_ok=True)
    events.write_text(
        json.dumps({"event_type": "chatter.assistant", "payload": {"text": text}}) + "\n"
    )
    return events


def _process(
    executor: Executor, launcher: Launcher | None = None, **kwargs: object
) -> ClaudeLoopProcess:
    return ClaudeLoopProcess(
        executor=executor,
        max_turns=1,
        max_dollars=0.25,
        launcher=launcher,
        environment=None if launcher is None else _environment(),
        **kwargs,  # type: ignore[arg-type]
    )


async def test_the_session_runs_through_the_launcher_and_its_container_is_removed(
    tmp_path: Path,
) -> None:
    _events(tmp_path)
    launcher = Launcher()
    executor = Executor(CommandResult(0, "", f"Run id: {RUN_ID}\n"), tmp_path)
    result = await _process(executor, launcher).run(_spec(tmp_path))
    assert result.response == "answer"
    argv, run_id, worktree, env = launcher.wrapped[0]
    assert argv[0] == "claudeloop" and worktree == tmp_path and run_id.startswith("design-")
    assert executor.calls[0][0].endswith("runtime-client") and executor.calls[0][1] == "run"
    assert launcher.killed == [run_id]
    assert (tmp_path / ".vibey" / "plans").is_dir()


async def test_a_failed_or_cancelled_session_still_removes_its_container(
    tmp_path: Path,
) -> None:
    launcher = Launcher()
    launcher.kill_raises = True  # a removal that fails never hides the session's own outcome
    failing = Executor(CommandResult(1, "", "boom"), tmp_path)
    with pytest.raises(RuntimeError, match="exit 1"):
        await _process(failing, launcher).run(_spec(tmp_path))
    cancelled = Executor(asyncio.CancelledError(), tmp_path)
    with pytest.raises(asyncio.CancelledError):
        await _process(cancelled, launcher).run(_spec(tmp_path))
    assert len(launcher.killed) == 2


async def test_a_run_for_a_level_the_process_does_not_give_is_refused(tmp_path: Path) -> None:
    executor = Executor(CommandResult(0, "", ""), tmp_path)
    with pytest.raises(ValueError, match="gives 'container'"):
        await _process(executor, Launcher()).run(_spec(tmp_path, IsolationLevel.WORKTREE))
    with pytest.raises(ValueError, match="gives 'worktree'"):
        await _process(executor).run(_spec(tmp_path, IsolationLevel.CONTAINER))
    assert executor.calls == []


def test_a_launcher_without_its_environment_or_the_reverse_is_refused() -> None:
    executor = Executor(CommandResult(0, "", ""), Path("."))
    for kwargs in ({"launcher": Launcher()}, {"environment": _environment()}):
        with pytest.raises(ValueError, match="both its launcher and the environment"):
            ClaudeLoopProcess(executor=executor, max_turns=1, max_dollars=0.25, **kwargs)  # type: ignore[arg-type]


async def test_a_planted_events_link_is_not_followed_and_the_session_gets_no_answer(
    tmp_path: Path,
) -> None:
    secret = tmp_path.parent / f"{tmp_path.name}-secret.jsonl"
    secret.write_text(json.dumps({"event_type": "chatter.assistant", "payload": {"text": "S"}}))
    events = tmp_path / ".claudeloop" / "runs" / RUN_ID / "events.jsonl"
    events.parent.mkdir(parents=True)
    os.symlink(secret, events)
    executor = Executor(CommandResult(0, "", f"Run id: {RUN_ID}\n"), tmp_path)
    with capture_logs() as logs:
        result = await _process(executor, Launcher()).run(_spec(tmp_path))
    assert result.response == ""
    assert any(entry["event"] == "session_file_untrusted" for entry in logs)


async def test_a_capacity_rejection_and_a_structured_answer_are_read_the_same_way(
    tmp_path: Path,
) -> None:
    events = _events(tmp_path, '{"items": []}')
    stderr = f"Run id: {RUN_ID}\n"
    result = await _process(Executor(CommandResult(1, "", stderr), tmp_path), Launcher()).run(
        _spec(tmp_path)
    )
    assert result.response == '{"items": []}'
    events.write_text(
        json.dumps(
            {
                "payload": {
                    "type": "RateLimitEvent",
                    "status": "rejected",
                    "resets_at": 4102444800,
                    "rate_limit_type": "five_hour",
                }
            }
        )
        + "\n"
    )
    from vibey.application.engine.models.capacity_deferred import CapacityDeferred

    with pytest.raises(CapacityDeferred):
        await _process(Executor(CommandResult(1, "", stderr), tmp_path), Launcher()).run(
            _spec(tmp_path)
        )


async def test_an_earlier_answer_to_the_same_plan_is_reused_in_a_container(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / ".claudeloop" / "runs" / RUN_ID
    _events(tmp_path, '{"ok": true}')
    plan = tmp_path / ".vibey" / "plans" / "00000000-0000-0000-0000-000000000123.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("# DESIGN\n")
    (run_dir / "meta.json").write_text(json.dumps({"plan_path": str(plan)}))
    executor = Executor(CommandResult(0, "", ""), tmp_path)
    launcher = Launcher()
    result = await _process(executor, launcher).run(_spec(tmp_path))
    assert result.run_id == RUN_ID and executor.calls == [] and launcher.wrapped == []


async def test_a_plan_path_outside_the_plans_directory_is_not_reused(tmp_path: Path) -> None:
    run_dir = tmp_path / ".claudeloop" / "runs" / RUN_ID
    _events(tmp_path, '{"ok": true}')
    elsewhere = tmp_path / "elsewhere.md"
    elsewhere.write_text("# DESIGN\n")
    (run_dir / "meta.json").write_text(json.dumps({"plan_path": str(elsewhere)}))
    (run_dir / "no_meta").mkdir()
    executor = Executor(CommandResult(0, "", f"Run id: {RUN_ID}\n"), tmp_path)
    await _process(executor, Launcher()).run(_spec(tmp_path))
    assert len(executor.calls) == 1


async def test_a_run_directory_without_a_meta_file_is_skipped(tmp_path: Path) -> None:
    _events(tmp_path, '{"ok": true}')
    executor = Executor(CommandResult(0, "", f"Run id: {RUN_ID}\n"), tmp_path)
    await _process(executor, Launcher()).run(_spec(tmp_path))
    assert len(executor.calls) == 1


async def test_a_detached_executor_gives_its_child_no_stdin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    class Child:
        returncode = 0

        async def communicate(self) -> tuple[bytes, bytes]:
            return b"", b""

    async def fake_create(*args: object, **kwargs: object) -> Child:
        seen.update(kwargs)
        return Child()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    await AsyncSubprocessExecutor(detach_stdin=True).execute((sys.executable,))
    assert seen["stdin"] == asyncio.subprocess.DEVNULL
    await AsyncSubprocessExecutor().execute((sys.executable,))
    assert seen["stdin"] is None


def test_the_factory_builds_a_host_process_without_isolation() -> None:
    process, level = ClaudeLoopProcessFactory().build(
        {}, max_turns=1, max_dollars=0.25, spend_recorder=None
    )
    assert level is IsolationLevel.WORKTREE and process._launcher is None


def test_the_factory_builds_a_contained_process_for_a_container_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(OciContainerExecutor, "detect_runtime", lambda: "docker")
    config = {
        "isolation": {
            "level": "container",
            "image": "vibey/job:1",
            "gate_image": "vibey/gate:1",
            "egress": ["api.anthropic.com"],
        }
    }
    process, level = ClaudeLoopProcessFactory().build(
        config, max_turns=1, max_dollars=0.25, spend_recorder=None
    )
    assert level is IsolationLevel.CONTAINER and process._launcher is not None
    assert process._environment is not None


async def test_an_unreadable_meta_file_is_skipped_not_fatal(tmp_path: Path) -> None:
    run_dir = tmp_path / ".claudeloop" / "runs" / RUN_ID
    _events(tmp_path, '{"ok": true}')
    (run_dir / "meta.json").write_text("{not json")
    executor = Executor(CommandResult(0, "", f"Run id: {RUN_ID}\n"), tmp_path)
    await _process(executor, Launcher()).run(_spec(tmp_path))
    assert len(executor.calls) == 1


def test_a_vm_project_keeps_design_on_the_host(monkeypatch: pytest.MonkeyPatch) -> None:
    from vibey.infrastructure.engine.services.vm_isolation import VmIsolation

    class VmLauncher(Launcher):
        level = IsolationLevel.VM

    monkeypatch.setattr(VmIsolation, "launcher_from", lambda raw, runner=None: VmLauncher())
    process, level = ClaudeLoopProcessFactory().build(
        {"isolation": {"level": "vm"}}, max_turns=1, max_dollars=0.25, spend_recorder=None
    )
    assert level is IsolationLevel.WORKTREE and process._launcher is None
