# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Service mode under a loop profile (ADR-0139): the worker's side and the loop's side."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.fakes.process import FakeExecutableLocator, ScriptedProcess, ScriptedProcessSpawner
from tests.infrastructure.engine.services.test_local_run_executor import _request
from tests.infrastructure.engine.services.test_service_engine_adapter import (
    DESCRIPTOR,
    Clock,
    Held,
    adapter,
    handle_in,
    result,
    spec,
)
from vibey.application.engine.contracts.run_web_access import RunWebAccess
from vibey.application.engine.contracts.session_grant import SessionGrant
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.services.run_args_policy import RunArgsPolicy
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.in_memory_loop_client import InMemoryLoopClient
from vibey.infrastructure.engine.services.local_run_executor import LocalRunExecutor
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper

PROFILE = RunProfileRef("boxed", "d" * 64)


class Launcher:
    def __init__(self, level: IsolationLevel) -> None:
        self.level = level
        self.wrapped: list[tuple[str, ...]] = []
        self.killed: list[str] = []

    async def wrap(
        self, argv: Sequence[str], *, run_id: str, worktree: Path, env: Mapping[str, str]
    ) -> list[str]:
        self.wrapped.append(tuple(argv))
        return ["docker", "run", "img", *argv]

    async def kill(self, run_id: str) -> None:
        self.killed.append(run_id)


class Profiles:
    def __init__(self, launcher: Launcher) -> None:
        self.launcher = launcher

    def reason_to_reject(self, request: object) -> str | None:
        return None

    def environment_for(self, request: object) -> EngineEnvironmentPolicy:
        return EngineEnvironmentPolicy()

    def launcher_for(self, request: object) -> Launcher:
        return self.launcher


def executor(
    tmp_path: Path, launcher: Launcher, *, fail: bool = False
) -> tuple[LocalRunExecutor, ScriptedProcessSpawner]:
    spawner = ScriptedProcessSpawner({} if fail else {("/usr/bin/docker",): ScriptedProcess})
    built = LocalRunExecutor(
        binaries={EngineId.GPTOSSLOOP: "fakeloop"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=spawner,
        locator=FakeExecutableLocator({"docker": "/usr/bin/docker"}),
        reaper=ProcessReaper(grace_seconds=1.0),
        base_environ={"PATH": "/usr/bin"},
        profiles=Profiles(launcher),
    )
    return built, spawner


async def test_a_container_run_is_wrapped_and_removed_once(tmp_path: Path) -> None:
    launcher = Launcher(IsolationLevel.CONTAINER)
    built, spawner = executor(tmp_path, launcher)
    request = _request(tmp_path, run_dir=".fakeloop/runs/r1")

    run = await built.start(request, env_overlay={})
    await run.wait(1)
    await run.release()
    await run.release()

    assert launcher.wrapped == [("fakeloop", "run", "plan.md")]
    [call] = spawner.spawns
    assert call.argv[:3] == ("/usr/bin/docker", "run", "img")
    assert launcher.killed == [str(request.run_id)]


async def test_a_failed_spawn_removes_the_container(tmp_path: Path) -> None:
    launcher = Launcher(IsolationLevel.CONTAINER)
    built, _ = executor(tmp_path, launcher, fail=True)
    request = _request(tmp_path)

    with pytest.raises(Exception):  # noqa: B017 - whatever the spawner raises
        await built.start(request, env_overlay={})

    assert launcher.killed == [str(request.run_id)]


@pytest.mark.parametrize(
    ("changes", "wrapped"),
    [({"run_dir": ".fakeloop/runs/r1"}, True), ({"purpose": RunPurpose.PROBE}, False)],
)
async def test_a_vm_takes_only_runs_with_a_run_directory(
    tmp_path: Path, changes: dict[str, object], wrapped: bool
) -> None:
    launcher = Launcher(IsolationLevel.VM)
    spawner = ScriptedProcessSpawner(
        {("/usr/bin/docker",): ScriptedProcess, ("fakeloop",): ScriptedProcess}
    )
    built = LocalRunExecutor(
        binaries={EngineId.GPTOSSLOOP: "fakeloop"},
        root=tmp_path / "work",
        policy=RunArgsPolicy(),
        spawner=spawner,
        locator=FakeExecutableLocator({"docker": "/usr/bin/docker"}),
        reaper=ProcessReaper(grace_seconds=1.0),
        base_environ={"PATH": "/usr/bin"},
        profiles=Profiles(launcher),
    )
    args = ("--version",) if "purpose" in changes else ("run", "plan.md")

    await built.start(_request(tmp_path, args=args, **changes), env_overlay={})

    assert bool(launcher.wrapped) is wrapped


async def test_a_linked_vibey_folder_is_refused(tmp_path: Path) -> None:
    built, _ = executor(tmp_path, Launcher(IsolationLevel.CONTAINER))
    request = _request(tmp_path)
    (tmp_path / "elsewhere").mkdir()
    (Path(request.cwd) / ".vibey").symlink_to(tmp_path / "elsewhere")

    assert "through a link" in str(built.reason_to_reject(request))


async def test_the_adapter_sends_the_profile_and_the_web_grant(tmp_path: Path) -> None:
    run = spec(
        tmp_path,
        isolation=IsolationLevel.CONTAINER,
        web=RunWebAccess(
            "hub",
            "http://127.0.0.1:8765",
            SessionGrant(tmp_path / "token", SimpleNamespace(run_id=None), "digest"),  # type: ignore[arg-type]
        ),
    )
    client = Held(run, result(run))
    service = adapter(client, isolation=IsolationLevel.CONTAINER, profile=PROFILE)

    handle = await service.start(run)

    [request] = client.submitted
    assert (request.profile, request.profile_digest) == ("boxed", PROFILE.digest)
    assert request.web_token_file == str(tmp_path / "token")
    assert request.web_reason is None
    assert (tmp_path / ".vibey" / "plans" / f"{run.run_id}.md").is_file()
    client.release.set()
    assert handle.run_id == run.run_id


async def test_the_adapter_sends_why_there_is_no_web(tmp_path: Path) -> None:
    web = RunWebAccess("none", reason="no token")
    run = spec(tmp_path, web=web)
    client = Held(run, result(run))

    await adapter(client).start(run)

    [request] = client.submitted
    assert (request.web_token_file, request.web_reason) == (None, web.reason)
    client.release.set()


async def test_probes_name_the_profile(tmp_path: Path) -> None:
    class Answering(InMemoryLoopClient):
        async def submit_and_wait(self, request: object, **waits: object):  # type: ignore[override, no-untyped-def]
            self.submitted.append(request)  # type: ignore[arg-type]
            return result(spec(tmp_path), exit_code=0)

    client = Answering(clock=Clock())

    await adapter(client, profile=PROFILE).preflight()

    assert {request.profile for request in client.submitted} == {"boxed"}


@pytest.mark.parametrize("level", [IsolationLevel.WORKTREE, IsolationLevel.CONTAINER])
async def test_the_diagnostic_tail_and_snapshot_are_read_from_the_volume(
    tmp_path: Path, level: IsolationLevel
) -> None:
    handle = handle_in(tmp_path)
    run_dir = tmp_path / DESCRIPTOR.state_dir / "runs" / str(handle.run_id)
    handle = type(handle)(
        run_id=handle.run_id, engine_id=handle.engine_id, run_dir=run_dir, pid=None
    )
    service = adapter(InMemoryLoopClient(clock=Clock()), isolation=level)
    assert service.diagnostic_tail(handle) == ""
    assert await service.snapshot(handle) is None
    diagnostics = tmp_path / ".vibey" / "diagnostics"
    diagnostics.mkdir(parents=True)
    (diagnostics / f"{handle.run_id}.stderr").write_text("boom\n")
    (run_dir / "snapshots").mkdir(parents=True)
    latest = run_dir / "snapshots" / "latest.json"
    latest.write_text("not json")
    assert await service.snapshot(handle) is None
    latest.write_text('{"session_id": "s1"}')

    assert service.diagnostic_tail(handle) == "[stderr] boom"
    snapshot = await service.snapshot(handle)
    assert snapshot is not None and snapshot.session_id == "s1"
