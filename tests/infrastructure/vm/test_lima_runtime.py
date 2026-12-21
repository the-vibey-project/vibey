# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import json
from pathlib import Path

import pytest

from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint
from vibey.infrastructure.engine.models.vm_config import VmConfig
from vibey.infrastructure.engine.models.vm_runtime_error import VmRuntimeError
from vibey.infrastructure.engine.models.vm_spec import VmSpec
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.interfaces.vm_runtime_interface import VmRuntimeInterface
from vibey.infrastructure.engine.services.lima_runtime import LimaRuntime


class FakeLima:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.results: dict[str, tuple[int, str, str]] = {}
        self.hang = False
        self.raises = False

    async def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        self.calls.append(argv)
        if self.raises:
            raise OSError("boom")
        if self.hang:
            await asyncio.Event().wait()  # never set: cut off by the timeout
        return self.results.get(argv[1], (0, "", ""))


def _runtime(fake: FakeLima, *, installed: bool = True, timeout: float = 5.0) -> VmRuntimeInterface:
    config = VmConfig("ubuntu-lts", cpus=3, memory_gib=6, disk_gib=30, limactl="lima-x")
    return LimaRuntime(
        config,
        fake,
        which=lambda _: "/bin/lima-x" if installed else None,
        start_timeout_seconds=timeout,
    )


def _spec(tmp_path: Path) -> VmSpec:
    return VmSpec("vibey-vm-w-r1", "r1", tmp_path, "host.lima.internal", 3128)


async def test_a_missing_binary_is_reported_in_doctor_terms() -> None:
    problem = await _runtime(FakeLima(), installed=False).diagnose()
    assert problem is not None
    assert "'lima-x' was not found" in problem
    assert "never installs" in problem and "vm_limactl" in problem


async def test_a_binary_that_does_not_answer_is_reported() -> None:
    fake = FakeLima()
    fake.results["--version"] = (1, "", "bad install")
    problem = await _runtime(fake).diagnose()
    assert problem is not None and "bad install" in problem


async def test_a_working_binary_has_no_problem() -> None:
    fake = FakeLima()
    assert await _runtime(fake).diagnose() is None
    assert fake.calls == [["lima-x", "--version"]]


async def test_create_confines_the_instance(tmp_path: Path) -> None:
    fake = FakeLima()
    await _runtime(fake).create(_spec(tmp_path))
    (argv,) = fake.calls
    assert argv[:7] == ["lima-x", "create", "--tty=false", "--name", "vibey-vm-w-r1", "--cpus", "3"]
    assert argv[7:11] == ["--memory", "6", "--disk", "30"]
    assert argv[-1] == "ubuntu-lts"
    sets = [argv[i + 1] for i, word in enumerate(argv) if word == "--set"]
    (mounts,) = (s for s in sets if s.startswith(".mounts"))
    # Only the worktree is mounted: `.mounts` is replaced, so the template's $HOME is not.
    assert json.loads(mounts.removeprefix(".mounts = ")) == [
        {"location": str(tmp_path.resolve()), "writable": True}
    ]
    (provision,) = (s for s in sets if s.startswith(".provision"))
    assert "tcp dport 3128 accept" in provision
    assert '.containerd = {"system": false, "user": false}' in sets
    assert ".ssh.forwardAgent = false" in sets
    assert any(s.startswith(".portForwards") and '"ignore": true' in s for s in sets)
    assert '.param = {"vibey_run": "r1"}' in sets


async def test_create_and_start_report_the_tooling_error(tmp_path: Path) -> None:
    fake = FakeLima()
    fake.results["create"] = (1, "", "no such template")
    with pytest.raises(VmRuntimeError, match="create failed: no such template"):
        await _runtime(fake).create(_spec(tmp_path))
    fake.results["start"] = (1, "", "no kvm")
    with pytest.raises(VmRuntimeError, match="start failed: no kvm"):
        await _runtime(fake).start("n")


async def test_start_that_hangs_is_cut_off() -> None:
    fake = FakeLima()
    fake.hang = True
    with pytest.raises(VmRuntimeError, match="did not finish"):
        await _runtime(fake, timeout=0.05).start("n")


async def test_start_boots_the_named_instance() -> None:
    fake = FakeLima()
    await _runtime(fake).start("n")
    assert fake.calls == [["lima-x", "start", "--tty=false", "n"]]


async def test_a_probe_returns_the_guest_exit_code() -> None:
    fake = FakeLima()
    fake.results["shell"] = (7, "", "")
    assert await _runtime(fake).probe("n", "true") == 7
    assert fake.calls == [["lima-x", "shell", "--tty=false", "n", "--", "bash", "-c", "true"]]


def test_the_shell_command_forwards_names_and_never_values(tmp_path: Path) -> None:
    argv = _runtime(FakeLima()).shell_argv(
        "n", ["claude", "-p"], worktree=tmp_path, forward=("API_KEY", "HOME"),
        fixed_env={"HTTPS_PROXY": "http://h:1"},
    )  # fmt: skip
    assert argv == [
        "env", "LIMA_SHELLENV_ALLOW=API_KEY,HOME", "lima-x", "shell", "--tty=false",
        "--workdir", str(tmp_path.resolve()), "n", "--", "env", "HTTPS_PROXY=http://h:1",
        "claude", "-p",
    ]  # fmt: skip


async def test_destroy_stops_deletes_and_confirms_the_instance_is_gone() -> None:
    fake = FakeLima()
    fake.results["list"] = (0, json.dumps({"name": "vibey-vm-other"}), "")
    assert await _runtime(fake).destroy("vibey-vm-w-r1") is True
    assert [c[1:3] for c in fake.calls] == [
        ["stop", "--force"],
        ["delete", "--force"],
        ["list", "--format"],
    ]


async def test_destroy_does_not_confirm_an_instance_that_is_still_listed() -> None:
    fake = FakeLima()
    fake.results["list"] = (0, json.dumps({"name": "vibey-vm-w-r1"}), "")
    assert await _runtime(fake).destroy("vibey-vm-w-r1") is False


async def test_destroy_does_not_confirm_when_the_listing_does_not_answer() -> None:
    fake = FakeLima()
    fake.results["list"] = (1, "", "daemon")
    assert await _runtime(fake).destroy("vibey-vm-w-r1") is False


async def test_destroy_never_raises_and_confirms_nothing_then() -> None:
    fake = FakeLima()
    fake.raises = True
    assert await _runtime(fake).destroy("n") is False


async def test_owned_lists_only_instances_with_the_prefix() -> None:
    fake = FakeLima()
    lines = [
        json.dumps({"name": "vibey-vm-a-1"}),
        json.dumps({"name": "default"}),
        "not json",
        json.dumps(["vibey-vm-x"]),
        json.dumps({"name": 5}),
    ]
    fake.results["list"] = (0, "\n".join(lines), "")
    assert await _runtime(fake).owned() == ["vibey-vm-a-1"]
    fake.results["list"] = (1, json.dumps({"name": "vibey-vm-b"}), "")
    assert await _runtime(fake).owned() == []


def test_the_runtime_and_gate_endpoint_satisfy_their_ports() -> None:
    assert isinstance(_runtime(FakeLima()), VmRuntimeInterface)
    assert GateEndpoint("host", "h:1").proxy == "h:1"
    runner: EgressGateLifecycle.DockerRunner = FakeLima()
    assert callable(runner)
