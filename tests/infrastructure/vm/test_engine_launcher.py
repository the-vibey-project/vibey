# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint
from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError
from vibey.infrastructure.engine.models.vm_runtime_unavailable import VmRuntimeUnavailable
from vibey.infrastructure.engine.models.vm_spec import VmSpec
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.vm_engine_launcher import VmEngineLauncher


class FakeRuntime:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.problem: str | None = None
        self.probe_codes: list[int] = [0, 0, 0, 0]
        self.gone = True
        self.fail_on: str | None = None
        self.instances: list[str] = []
        self.specs: list[VmSpec] = []

    async def diagnose(self) -> str | None:
        self.events.append("diagnose")
        return self.problem

    async def create(self, spec: VmSpec) -> None:
        self.events.append("create")
        self.specs.append(spec)
        if self.fail_on == "create":
            raise VmRuntimeError("no")

    async def start(self, name: str) -> None:
        self.events.append("start")
        if self.fail_on == "start":
            raise VmRuntimeError("no")

    async def probe(self, name: str, script: str) -> int:
        self.events.append(f"probe:{script.split()[0]}")
        return self.probe_codes.pop(0)

    def shell_argv(self, name, argv, *, worktree, forward, fixed_env):  # type: ignore[no-untyped-def]
        return ["shell", name, ",".join(forward), repr(dict(fixed_env)), *argv]

    async def destroy(self, name: str) -> bool:
        self.events.append(f"destroy:{name}")
        return self.gone

    async def owned(self) -> list[str]:
        return self.instances


class FakeGate:
    def __init__(self) -> None:
        self.stopped = 0
        self.fail = False

    async def ensure(self) -> GateEndpoint:
        return GateEndpoint("host", "host.lima.internal:3128")

    async def stop(self) -> None:
        self.stopped += 1
        if self.fail:
            raise RuntimeError("stop failed")


class FakeSeal:
    path = Path("/wt/.git")
    taken: list[Path] = []
    restored = 0
    quarantined = 0

    @classmethod
    def take(cls, worktree: Path) -> "FakeSeal":
        cls.taken.append(worktree)
        return cls()

    def quarantine(self) -> None:
        FakeSeal.quarantined += 1

    def restore(self) -> bool:
        FakeSeal.restored += 1
        return False


@pytest.fixture(autouse=True)
def _reset() -> None:
    FakeSeal.taken, FakeSeal.restored, FakeSeal.quarantined = [], 0, 0


def _launcher(runtime: FakeRuntime, gate: FakeGate | None = None) -> VmEngineLauncher:
    return VmEngineLauncher(runtime, gate or FakeGate(), worker="w1", seal=FakeSeal)  # type: ignore[arg-type]


async def test_a_run_is_a_labelled_vm_proved_closed_before_the_engine_starts(
    tmp_path: Path,
) -> None:
    runtime = FakeRuntime()
    launcher = _launcher(runtime)
    assert isinstance(launcher, EngineLauncherInterface)
    argv = await launcher.wrap(["claude", "-p"], run_id="r1", worktree=tmp_path, env={"KEY": "v"})
    assert runtime.events == [
        "diagnose", "create", "start", "probe:timeout", "probe:!", "probe:!", "probe:!",
    ]  # fmt: skip
    assert runtime.specs[0].name == "vibey-vm-w1-r1"
    assert (runtime.specs[0].proxy_host, runtime.specs[0].proxy_port) == (
        "host.lima.internal",
        3128,
    )
    assert FakeSeal.taken == [tmp_path]
    assert argv[:3] == ["shell", "vibey-vm-w1-r1", "KEY"]
    assert "'HTTPS_PROXY': 'http://host.lima.internal:3128'" in argv[3]
    assert "'NO_PROXY': ''" in argv[3]
    assert argv[4:] == ["claude", "-p"]
    assert "v" not in argv  # the value of the variable never reaches the command


@pytest.mark.parametrize("failing", [0, 1, 2, 3])
async def test_a_guest_that_fails_any_proof_is_destroyed_and_never_used(
    tmp_path: Path, failing: int
) -> None:
    runtime = FakeRuntime()
    runtime.probe_codes = [1 if i == failing else 0 for i in range(4)]
    launcher = _launcher(runtime)
    with pytest.raises(VmRuntimeError, match="vm isolation not established"):
        await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    assert runtime.events[-1] == "destroy:vibey-vm-w1-r1"
    await launcher.kill("r1")  # nothing was recorded, so nothing more happens
    assert runtime.events.count("destroy:vibey-vm-w1-r1") == 1


@pytest.mark.parametrize("stage", ["create", "start"])
async def test_a_vm_that_does_not_come_up_is_destroyed(tmp_path: Path, stage: str) -> None:
    runtime = FakeRuntime()
    runtime.fail_on = stage
    with pytest.raises(VmRuntimeError):
        await _launcher(runtime).wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    assert runtime.events[-1] == "destroy:vibey-vm-w1-r1"


async def test_absent_tooling_fails_closed_with_the_doctor_message(tmp_path: Path) -> None:
    runtime = FakeRuntime()
    runtime.problem = "vibey doctor: install Lima"
    launcher = _launcher(runtime)
    with pytest.raises(VmRuntimeUnavailable, match="install Lima"):
        await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    assert runtime.events == ["diagnose"]


async def test_tooling_is_checked_once_after_it_answers(tmp_path: Path) -> None:
    runtime = FakeRuntime()
    runtime.probe_codes = [0] * 8
    launcher = _launcher(runtime)
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    await launcher.wrap(["x"], run_id="r2", worktree=tmp_path, env={})
    assert runtime.events.count("diagnose") == 1


async def test_kill_destroys_the_vm_then_restores_the_gitlink(tmp_path: Path) -> None:
    runtime = FakeRuntime()
    launcher = _launcher(runtime)
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    await launcher.kill("r1")
    assert runtime.events[-1] == "destroy:vibey-vm-w1-r1"
    assert FakeSeal.restored == 1
    await launcher.kill("r1")
    assert FakeSeal.restored == 1


async def test_close_destroys_every_run_and_the_gate_and_never_raises(tmp_path: Path) -> None:
    runtime, gate = FakeRuntime(), FakeGate()
    gate.fail = True
    runtime.probe_codes = [0] * 8
    launcher = _launcher(runtime, gate)
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    await launcher.wrap(["x"], run_id="r2", worktree=tmp_path, env={})
    await launcher.close()
    assert {e for e in runtime.events if e.startswith("destroy")} == {
        "destroy:vibey-vm-w1-r1", "destroy:vibey-vm-w1-r2",
    }  # fmt: skip
    assert gate.stopped == 1


async def test_a_failing_restore_does_not_fail_close(tmp_path: Path) -> None:
    class Broken(FakeSeal):
        def restore(self) -> bool:
            raise OSError("read-only")

        path = Path("x")

    launcher = VmEngineLauncher(FakeRuntime(), FakeGate(), worker="w", seal=Broken)  # type: ignore[arg-type]
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    assert await launcher.close() is None


async def test_orphans_are_the_prefixed_instances_this_launcher_did_not_start(
    tmp_path: Path,
) -> None:
    runtime = FakeRuntime()
    launcher = _launcher(runtime)
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    runtime.instances = ["vibey-vm-w1-r1", "vibey-vm-old-r9"]
    assert await launcher.orphans() == ["vibey-vm-old-r9"]
    assert await launcher.reap_orphans() == ["vibey-vm-old-r9"]
    assert runtime.events[-1] == "destroy:vibey-vm-old-r9"


async def test_close_all_closes_every_launcher_once() -> None:
    gate = FakeGate()
    _launcher(FakeRuntime(), gate)
    closed = await VmEngineLauncher.close_all()
    assert closed >= 1 and gate.stopped >= 1
    assert await VmEngineLauncher.close_all() == 0


def test_a_launcher_names_itself_when_not_told_to() -> None:
    launcher = VmEngineLauncher(FakeRuntime(), FakeGate())  # type: ignore[arg-type]
    assert launcher.name("r1").startswith("vibey-vm-") and launcher.name("r1").endswith("-r1")


async def test_a_vm_not_confirmed_deleted_is_not_followed_by_a_restore(tmp_path: Path) -> None:
    runtime = FakeRuntime()
    launcher = _launcher(runtime)
    await launcher.wrap(["x"], run_id="r1", worktree=tmp_path, env={})
    runtime.gone = False
    with pytest.raises(VmRuntimeError, match="not confirmed deleted.*git fails"):
        await launcher.kill("r1")
    assert (FakeSeal.restored, FakeSeal.quarantined) == (0, 1)
    runtime.gone = True  # the retry, from `close` or the caller, finds it gone
    await launcher.kill("r1")
    assert FakeSeal.restored == 1


async def test_a_vm_that_will_not_delete_after_a_failed_start_is_logged_not_hidden(
    tmp_path: Path,
) -> None:
    runtime = FakeRuntime()
    runtime.fail_on = "start"
    runtime.gone = False
    with pytest.raises(VmRuntimeError, match="^no$"):
        await _launcher(runtime).wrap(["x"], run_id="r1", worktree=tmp_path, env={})


async def test_reaping_reports_only_what_is_confirmed_gone(tmp_path: Path) -> None:
    runtime = FakeRuntime()
    runtime.instances = ["vibey-vm-old-r9"]
    runtime.gone = False
    launcher = _launcher(runtime)
    assert await launcher.reap_orphans() == []
