# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A loop runs one request as its own adapter's subprocess, and nothing else (#560)."""

import asyncio
import json
import os
import signal
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.loops import FakeLocalRunExecutor
from tests.fakes.process import FakeExecutableLocator, ScriptedProcess, ScriptedProcessSpawner
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.services.run_args_policy import RunArgsPolicy
from vibey.infrastructure.engine.services.asyncio_process_spawner import AsyncioProcessSpawner
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interfaces.local_run_executor_interface import (
    LocalRunExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_run_interface import LocalRunInterface
from vibey.infrastructure.engine.services.local_run_executor import LocalRunExecutor
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
ENGINE = EngineId.GPTOSSLOOP


def _bin_dir(tmp_path: Path, script: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    binary = bin_dir / "fakeloop"
    binary.write_text(f"#!/bin/sh\n{script}\n")
    binary.chmod(0o755)
    return bin_dir


def _request(tmp_path: Path, **overrides: object) -> RunRequest:
    cwd = tmp_path / "work" / "wt"
    cwd.mkdir(parents=True, exist_ok=True)
    fields: dict[str, object] = {
        "run_id": uuid4(),
        "loop_id": Loop.SOVEREIGNLOOP,
        "engine_id": ENGINE.value,
        "route_id": None,
        "model_pin": None,
        "purpose": RunPurpose.RUN,
        "args": ("run", "plan.md"),
        "cwd": str(cwd),
        "run_dir": None,
        "supersedes": None,
        "deadline_seconds": 60,
        "start_by": NOW + timedelta(minutes=5),
        "capture_output": False,
        "requested_at": NOW,
        "caller": "test",
    }
    fields.update(overrides)
    return RunRequest(**fields)  # type: ignore[arg-type]


def _real(tmp_path: Path, bin_dir: Path) -> LocalRunExecutor:
    path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
    return LocalRunExecutor(
        binaries={ENGINE: str(bin_dir / "fakeloop"), EngineId.QWENLOOP: "vibey-no-such-l24"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=AsyncioProcessSpawner(),
        locator=ExecutableLocator(),
        reaper=ProcessReaper(grace_seconds=2.0),
        base_environ={**os.environ, "PATH": path},
    )


def _scripted(
    tmp_path: Path,
    process: ScriptedProcess | None = None,
    *,
    paths: dict[str, str] | None = None,
) -> tuple[LocalRunExecutor, ScriptedProcessSpawner]:
    spawned = process or ScriptedProcess()
    spawner = ScriptedProcessSpawner(
        {("fakeloop",): lambda: spawned, ("/opt/engines/fakeloop",): lambda: spawned}
    )
    executor = LocalRunExecutor(
        binaries={ENGINE: "fakeloop"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=spawner,
        locator=FakeExecutableLocator(paths or {}),
        reaper=ProcessReaper(grace_seconds=1.0),
        base_environ={
            "PATH": "/orch/.venv/bin:/usr/bin",
            "VIRTUAL_ENV": "/orch/.venv",
            "HOME": "/home/fake",
            "GPTOSSLOOP_MODEL": "old",
        },
        python_env=OrchestratorPythonEnv({"VIRTUAL_ENV": "/orch/.venv"}),
    )
    return executor, spawner


async def test_runs_the_engine_and_returns_its_exit_code(tmp_path: Path) -> None:
    script = (
        'echo "ran $*"\nmkdir -p "$PWD/.fakeloop/runs/r1"\n'
        'printf \'{"status": "finished"}\' > "$PWD/.fakeloop/runs/r1/meta.json"\nexit 3'
    )
    executor = _real(tmp_path, _bin_dir(tmp_path, script))
    request = _request(tmp_path, run_dir=".fakeloop/runs/r1")

    run = await executor.start(request, env_overlay={})

    assert await run.wait(10) == 3
    assert run.meta_status() == "finished"
    assert run.run_dir == Path(request.cwd) / ".fakeloop/runs/r1"
    assert run.pid > 0
    assert run.output() == (None, None)
    log = Path(request.cwd) / ".vibey" / "diagnostics" / f"{request.run_id}.stdout"
    assert log.read_text() == "ran run plan.md\n"


async def test_probe_output_is_captured_and_capped(tmp_path: Path) -> None:
    script = "head -c 70000 /dev/zero | tr '\\000' x\nprintf tail\nprintf warn >&2"
    executor = _real(tmp_path, _bin_dir(tmp_path, script))
    request = _request(tmp_path, purpose=RunPurpose.PROBE, args=("--version",), capture_output=True)

    run = await executor.start(request, env_overlay={})

    assert await run.wait(10) == 0
    stdout, stderr = run.output()
    assert stdout is not None
    assert len(stdout) == 65536 and stdout.endswith("tail")
    assert stderr == "warn"
    assert not (Path(request.cwd) / ".vibey").exists()


async def test_stop_writes_the_inbox_then_kills_after_grace(tmp_path: Path) -> None:
    executor = _real(tmp_path, _bin_dir(tmp_path, "sleep 30"))
    request = _request(tmp_path, run_dir=".fakeloop/runs/r2")
    run = await executor.start(request, env_overlay={})

    await run.stop(0.2)

    [stop] = (Path(request.cwd) / ".fakeloop/runs/r2/control/inbox").glob("*-stop.json")
    assert json.loads(stop.read_text()) == {"type": "stop"}
    assert await run.wait(5) == -signal.SIGKILL


async def test_stop_does_not_kill_a_run_that_exits_within_grace(tmp_path: Path) -> None:
    executor = _real(tmp_path, _bin_dir(tmp_path, "sleep 0.2\nexit 5"))
    request = _request(tmp_path)
    run = await executor.start(request, env_overlay={})

    await run.stop(5.0)

    assert await run.wait(1) == 5
    assert not (Path(request.cwd) / ".fakeloop").exists()


async def test_start_resolves_isolates_and_starts_a_session(tmp_path: Path) -> None:
    executor, spawner = _scripted(tmp_path, paths={"fakeloop": "/opt/engines/fakeloop"})
    request = _request(tmp_path)

    run = await executor.start(request, env_overlay={"GPTOSSLOOP_MODEL": "gpt-oss:20b"})

    [call] = spawner.spawns
    assert call.argv == ("/opt/engines/fakeloop", "run", "plan.md")
    assert "VIRTUAL_ENV" not in call.env
    assert call.env["PATH"] == "/usr/bin"
    assert call.env["HOME"] == "/home/fake"
    assert call.env["GPTOSSLOOP_MODEL"] == "gpt-oss:20b"
    assert call.cwd == Path(request.cwd)
    assert call.start_new_session is True
    assert await run.wait(1) == 0


# Fake values only: the names are what is under test.
_SERVICE_SECRETS = {
    "VIBEY_PG_URL": "postgresql://fake:fake@db.invalid/fake",
    "PGPASSWORD": "fake-pg",
    "PGHOST": "db.invalid",
    "DATABASE_URL": "postgresql://fake@db.invalid/fake",
    "VIBEY_AMQP_URL": "amqp://fake:fake@broker.invalid/",
    "GH_TOKEN": "fake-gh",
    "UNDECLARED_SECRET": "fake-undeclared",
    "VIBEY_HUB_URL": "http://127.0.0.1:1",
    "VIBEY_WEB_TOKEN_FILE": "/fake/token",
    "VIBEY_WEB_STATE": "hub",
    "BRAVE_SEARCH_API_KEY": "fake-brave",
}


async def _spawned_env(tmp_path: Path, engine: EngineId, base: dict[str, str]) -> dict[str, str]:
    spawner = ScriptedProcessSpawner({("fakeloop",): ScriptedProcess})
    executor = LocalRunExecutor(
        binaries={engine: "fakeloop"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=spawner,
        locator=FakeExecutableLocator({}),
        reaper=ProcessReaper(grace_seconds=1.0),
        base_environ=base,
        python_env=OrchestratorPythonEnv({}),
    )
    run = await executor.start(_request(tmp_path, engine_id=engine.value), env_overlay={})
    assert await run.wait(1) == 0
    return dict(spawner.spawns[0].env)


@pytest.mark.parametrize("engine", list(EngineId))
async def test_a_session_gets_none_of_the_services_secrets(
    tmp_path: Path, engine: EngineId
) -> None:
    env = await _spawned_env(tmp_path, engine, {"PATH": "/usr/bin", **_SERVICE_SECRETS})

    assert env == {
        "PATH": "/usr/bin",
        "VIBEY_WEB_STATE": "none:not-given",
    }


async def test_each_adapter_gets_only_its_own_declared_variables(tmp_path: Path) -> None:
    base = {"ANTHROPIC_API_KEY": "fake-a", "OPENAI_API_KEY": "fake-o"}

    claude = await _spawned_env(tmp_path, EngineId.CLAUDELOOP, base)
    codex = await _spawned_env(tmp_path, EngineId.CODEXLOOP, base)

    assert claude["ANTHROPIC_API_KEY"] == "fake-a" and "OPENAI_API_KEY" not in claude
    assert codex["OPENAI_API_KEY"] == "fake-o" and "ANTHROPIC_API_KEY" not in codex


async def test_the_test_harness_route_still_reaches_a_session(tmp_path: Path) -> None:
    base = {"VIBEY_HARNESS_ROUTE": "auto", "VIBEY_HARNESS_WAIT_SECONDS": "5"}

    env = await _spawned_env(tmp_path, ENGINE, base)

    assert env == {**base, "VIBEY_WEB_STATE": "none:not-given"}


async def test_an_unresolved_binary_is_spawned_by_name(tmp_path: Path) -> None:
    executor, spawner = _scripted(tmp_path)

    run = await executor.start(_request(tmp_path), env_overlay={})

    assert spawner.spawns[0].argv[0] == "fakeloop"
    assert await run.wait(1) == 0


async def test_a_missing_binary_raises_file_not_found(tmp_path: Path) -> None:
    executor = _real(tmp_path, _bin_dir(tmp_path, "true"))

    with pytest.raises(FileNotFoundError):
        await executor.start(_request(tmp_path, engine_id=EngineId.QWENLOOP.value), env_overlay={})


async def test_control_maps_commands_to_inbox_files(tmp_path: Path) -> None:
    executor, _ = _scripted(tmp_path, ScriptedProcess(hang=True))
    request = _request(tmp_path, run_dir=".fakeloop/runs/r3")
    run = await executor.start(request, env_overlay={})
    run_dir = Path(request.cwd) / ".fakeloop/runs/r3"

    assert run.control(RunControlCommand.STOP, None)
    assert run.control(RunControlCommand.PROMPT_NOW, "a")
    assert run.control(RunControlCommand.PROMPT_AT_BREAK, "b")
    assert not run.control(RunControlCommand.WIND_DOWN, None)
    assert not run.control(RunControlCommand.SUPERSEDE, None)

    [stop] = (run_dir / "control/inbox").iterdir()
    assert json.loads(stop.read_text()) == {"type": "stop"}
    prompts = sorted(json.loads(p.read_text())["text"] for p in (run_dir / "inbox").iterdir())
    assert prompts == ["a", "b"]
    assert await run.wait(0.01) is None
    assert run.output() == (None, None)


async def test_a_run_without_a_run_dir_takes_no_command(tmp_path: Path) -> None:
    executor, _ = _scripted(tmp_path)
    run = await executor.start(_request(tmp_path), env_overlay={})

    assert not run.control(RunControlCommand.STOP, None)
    assert run.meta_status() is None
    assert await run.wait(1) == 0


async def test_a_failed_spawn_closes_the_output_files(tmp_path: Path) -> None:
    executor = LocalRunExecutor(
        binaries={ENGINE: "fakeloop"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=ScriptedProcessSpawner({}),
        locator=FakeExecutableLocator({}),
        reaper=ProcessReaper(grace_seconds=1.0),
        base_environ={},
    )

    with pytest.raises(FileNotFoundError):
        await executor.start(_request(tmp_path), env_overlay={})


def test_rejects_each_unsafe_request(tmp_path: Path) -> None:
    executor, _ = _scripted(tmp_path)
    root = tmp_path / "work"
    (tmp_path / "elsewhere").mkdir()
    root.mkdir(exist_ok=True)
    (root / "escape").symlink_to(tmp_path / "elsewhere")

    assert executor.reason_to_reject(_request(tmp_path, engine_id="codexloop")) == (
        "engine codexloop is not an adapter of this loop"
    )
    assert executor.reason_to_reject(_request(tmp_path, args=())) == "args must not be empty"
    for cwd in (str(tmp_path / "elsewhere"), str(root / "escape")):
        reason = executor.reason_to_reject(_request(tmp_path, cwd=cwd))
        assert reason == f"cwd {cwd} is outside the loop root {root}"
    request = _request(tmp_path)
    (Path(request.cwd) / "out").symlink_to(tmp_path / "elsewhere")
    assert executor.reason_to_reject(_request(tmp_path, run_dir="out")) == (
        f"run_dir out is outside cwd {request.cwd}"
    )
    assert executor.reason_to_reject(request) is None
    assert executor.reason_to_reject(_request(tmp_path, run_dir=".fakeloop/r")) is None


async def test_meta_status_reads_only_a_status_string(tmp_path: Path) -> None:
    executor, _ = _scripted(tmp_path)
    request = _request(tmp_path, run_dir="r")
    run = await executor.start(request, env_overlay={})
    meta = Path(request.cwd) / "r" / "meta.json"

    assert run.meta_status() is None
    meta.parent.mkdir(parents=True)
    for body, expected in (
        ("not json", None),
        ('["x"]', None),
        ('{"status": 7}', None),
        ('{"status": "failed"}', "failed"),
    ):
        meta.write_text(body)
        assert run.meta_status() == expected
    meta.unlink()
    meta.mkdir()
    assert run.meta_status() is None
    assert await run.wait(1) == 0


async def test_classes_and_fakes_satisfy_their_interfaces(tmp_path: Path) -> None:
    executor, _ = _scripted(tmp_path)
    run = await executor.start(_request(tmp_path), env_overlay={})
    assert isinstance(executor, LocalRunExecutorInterface)
    assert isinstance(run, LocalRunInterface)
    assert await run.wait(1) == 0

    fake = FakeLocalRunExecutor(hang=True, reject="no", stdout="o", meta_status="m")
    assert isinstance(fake, LocalRunExecutorInterface)
    request = _request(tmp_path, run_dir="r")
    assert fake.reason_to_reject(request) == "no"
    hanging = await fake.start(request, env_overlay={"A": "1"})
    assert isinstance(hanging, LocalRunInterface)
    assert await hanging.wait(0.01) is None
    await hanging.stop(1.0)
    hanging.finish(0)
    assert await hanging.wait(1) == -9
    assert (hanging.stops, hanging.pid, hanging.output(), hanging.meta_status()) == (
        [1.0],
        4242,
        ("o", None),
        "m",
    )
    assert hanging.run_dir == Path(request.cwd) / "r"
    assert hanging.control(RunControlCommand.STOP, None)
    plain = await FakeLocalRunExecutor().start(_request(tmp_path), env_overlay={})
    assert plain.run_dir is None and await plain.wait(1) == 0
    with pytest.raises(OSError):
        await FakeLocalRunExecutor(start_error=OSError("gone")).start(request, env_overlay={})
    await asyncio.sleep(0)
