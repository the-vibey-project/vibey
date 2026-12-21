# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import sys
from pathlib import Path

import pytest

from vibey.domain.engine.services.egress_policy import EgressPolicy
from vibey.infrastructure.engine.models.container_network_error import ContainerNetworkError
from vibey.infrastructure.engine.models.docker_cli import DockerCli
from vibey.infrastructure.engine.models.egress_gate_error import EgressGateError
from vibey.infrastructure.engine.models.gate_endpoint import GateEndpoint
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.egress_gate_lifecycle import EgressGateLifecycle
from vibey.infrastructure.engine.services.engine_container_launcher import EngineContainerLauncher
from vibey.infrastructure.engine.services.interfaces.egress_gate_lifecycle_interface import (
    EgressGateLifecycleInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)


class FakeDocker:
    """Answers docker calls from a table of (first words -> result), recording every call."""

    def __init__(self, *, exists: bool = True, internal: str = "true", up: bool = True) -> None:
        self.calls: list[list[str]] = []
        self.exists = exists
        self.internal = internal
        self.up = up
        self.fail: set[str] = set()

    async def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        self.calls.append(argv)
        verb = argv[1]
        if verb in self.fail:
            return 1, "", "boom"
        if argv[1:3] == ["network", "inspect"]:
            if "-f" in argv:
                return 0, self.internal, ""
            return (0 if self.exists else 1), "", ""
        if verb == "logs":
            return 0, "egress gate up: allow=[]" if self.up else "", ""
        return 0, "", ""

    def verbs(self) -> list[str]:
        return [" ".join(c[1:3]) for c in self.calls]


async def _no_sleep(_: float) -> None:
    return None


def _gate(docker: FakeDocker, tmp_path: Path, *entries: str, wait: int = 3) -> EgressGateLifecycle:
    return EgressGateLifecycle(
        EgressPolicy.parse(entries),
        image="py:3",
        runner=docker,
        gate_dir=tmp_path,
        wait_seconds=wait,
        sleep=_no_sleep,
    )


async def test_the_gate_starts_with_the_allow_list_and_no_model_server(tmp_path: Path) -> None:
    docker = FakeDocker()
    gate = _gate(docker, tmp_path, "api.anthropic.com", "*.pypi.org")
    endpoint = await gate.ensure()
    assert endpoint == GateEndpoint(gate._network, f"{gate._name}:3128")
    run = next(c for c in docker.calls if c[1] == "run")
    assert "EGRESS_ALLOW=api.anthropic.com,*.pypi.org" in run
    assert "EGRESS_MODEL_GATE=off" in run
    assert f"{tmp_path}:/egress:ro" in run
    assert docker.verbs()[-3:] == ["run -d", "network connect", f"logs {gate._name}"]


async def test_a_missing_network_is_created_internal(tmp_path: Path) -> None:
    docker = FakeDocker(exists=False)
    gate = _gate(docker, tmp_path)
    await gate.ensure()
    created = next(c for c in docker.calls if c[1:3] == ["network", "create"])
    assert created[3] == "--internal" and created[-1] == gate._network


async def test_a_network_that_is_not_internal_is_refused_before_any_gate_starts(
    tmp_path: Path,
) -> None:
    docker = FakeDocker(internal="false")
    with pytest.raises(ContainerNetworkError, match="not --internal"):
        await _gate(docker, tmp_path).ensure()
    assert not any(c[1] == "run" for c in docker.calls)


async def test_ensure_is_idempotent_and_stop_forgets_the_endpoint(tmp_path: Path) -> None:
    docker = FakeDocker()
    gate = _gate(docker, tmp_path)
    first = await gate.ensure()
    count = len(docker.calls)
    assert await gate.ensure() is first
    assert len(docker.calls) == count
    await gate.stop()
    assert docker.calls[-1][:3] == ["docker", "network", "rm"]
    await gate.ensure()
    assert len(docker.calls) > count + 1


async def test_a_gate_that_never_says_it_is_up_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(EgressGateError, match="did not come up"):
        await _gate(FakeDocker(up=False), tmp_path).ensure()


async def test_a_failing_docker_step_is_an_error(tmp_path: Path) -> None:
    docker = FakeDocker()
    docker.fail.add("run")
    with pytest.raises(EgressGateError, match="docker run failed: boom"):
        await _gate(docker, tmp_path).ensure()


def test_the_shipped_gate_directory_holds_the_gate() -> None:
    gate = EgressGateLifecycle(EgressPolicy(), image="i", runner=FakeDocker())
    assert (gate._gate_dir / "egress_gate.py").is_file()


async def test_the_launcher_runs_the_engine_behind_the_gate_with_secrets_by_name(
    tmp_path: Path,
) -> None:
    docker = FakeDocker()
    gate = _gate(docker, tmp_path, "api.anthropic.com")
    launcher = EngineContainerLauncher(gate, image="job:1", runner=docker)
    argv = await launcher.wrap(
        ["claudeloop", "run"],
        run_id="r1",
        worktree=tmp_path,
        env={"ANTHROPIC_API_KEY": "sk-secret", "PATH": "/usr/bin"},
    )
    assert argv[:6] == ["docker", "run", "--rm", "-i", "--init", "--name"]
    assert argv[6] == "vibey-run-r1"
    assert f"--network={gate._network}" in argv
    assert "sk-secret" not in " ".join(argv)
    assert "ANTHROPIC_API_KEY" in argv and "PATH" in argv
    assert f"HTTPS_PROXY=http://{gate._name}:3128" in argv
    assert f"{tmp_path.resolve()}:{tmp_path.resolve()}:rw" in argv
    assert argv[-3:] == ["job:1", "claudeloop", "run"]


async def test_kill_removes_the_run_container(tmp_path: Path) -> None:
    docker = FakeDocker()
    launcher = EngineContainerLauncher(_gate(docker, tmp_path), image="j", runner=docker)
    await launcher.kill("r9")
    assert docker.calls[-1] == ["docker", "rm", "-f", "vibey-run-r9"]


def test_worktree_or_unset_isolation_builds_no_launcher() -> None:
    for config in ({}, {"isolation": {"level": "worktree"}}, {"isolation": {}}):
        assert ContainerIsolation.from_config(config)._launcher is None


def test_container_isolation_builds_a_launcher_from_the_record() -> None:
    config = {
        "isolation": {
            "level": "container",
            "image": " j:1 ",
            "gate_image": "p:3",
            "egress": ["a.com"],
        }
    }
    isolation = ContainerIsolation.from_config(config, runner=FakeDocker())
    assert isinstance(isolation._launcher, EngineLauncherInterface)


def test_identical_policies_get_distinct_networks_and_gates(tmp_path: Path) -> None:
    a, b = _gate(FakeDocker(), tmp_path, "a.com"), _gate(FakeDocker(), tmp_path, "b.com")
    assert a._network != b._network
    same = _gate(FakeDocker(), tmp_path, "a.com")
    assert a._network != same._network, "identical policies must not share a network"
    assert a._name != same._name


async def test_the_git_path_is_mounted_read_only_over_the_worktree(tmp_path: Path) -> None:
    (tmp_path / ".git").write_text("gitdir: /elsewhere")
    docker = FakeDocker()
    launcher = EngineContainerLauncher(_gate(docker, tmp_path), image="j:1", runner=docker)
    argv = await launcher.wrap(["e"], run_id="r", worktree=tmp_path, env={})
    root = tmp_path.resolve()
    assert f"{root}/.git:{root}/.git:ro" in argv
    assert argv.index(f"{root}/.git:{root}/.git:ro") > argv.index(f"{root}:{root}:rw")


@pytest.mark.parametrize("image", ["--privileged", "-v /:/h", "a b", "UPPER", "a:", "x@sha256:12"])
def test_an_image_that_could_be_read_as_an_option_is_refused(image: str) -> None:
    config = {"isolation": {"level": "container", "image": image, "gate_image": "p:3"}}
    with pytest.raises(ValueError, match="container image reference"):
        ContainerIsolation.from_config(config)


@pytest.mark.parametrize(
    "image",
    ["python:3.12-slim", "ghcr.io/org/job:1", "localhost:5000/a/b", "a/b@sha256:" + "0" * 64],
)
def test_ordinary_image_references_are_accepted(image: str) -> None:
    config = {"isolation": {"level": "container", "image": image, "gate_image": "p:3"}}
    assert ContainerIsolation.from_config(config, runner=FakeDocker())._launcher is not None


@pytest.mark.parametrize(
    ("record", "message"),
    [
        ("nope", "must be an object"),
        ({"level": "chroot"}, "has no runtime"),
        ({"level": "container", "gate_image": "p"}, "isolation.image is required"),
        (
            {"level": "container", "image": "i", "gate_image": " "},
            "isolation.gate_image is required",
        ),
        (
            {"level": "container", "image": "i", "gate_image": "p", "egress": "a.com"},
            "must be a list",
        ),
        (
            {"level": "container", "image": "i", "gate_image": "p", "egress": ["*"]},
            "isolation.egress",
        ),
    ],
)
def test_a_bad_isolation_record_stops_the_worker(record: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ContainerIsolation.from_config({"isolation": record})


def test_only_loop_process_adapters_are_moved_into_a_container() -> None:
    from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
        ClaudeloopLocalDescriptors,
    )
    from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter

    config = {"isolation": {"level": "container", "image": "i", "gate_image": "p"}}
    on = ContainerIsolation.from_config(config, runner=FakeDocker())
    adapter = LoopProcessAdapter(descriptor=ClaudeloopLocalDescriptors.CLAUDELOOP)
    assert on.applied_to(adapter).launcher is on._launcher  # type: ignore[attr-defined]
    scripted = object()
    assert on.applied_to(scripted) is scripted  # type: ignore[arg-type]
    off = ContainerIsolation.from_config({})
    assert off.applied_to(adapter) is adapter


async def test_the_docker_cli_returns_code_and_streams() -> None:
    code, out, err = await DockerCli()(
        [sys.executable, "-c", "import sys; print('o'); print('e', file=sys.stderr); sys.exit(3)"]
    )
    assert (code, out.strip(), err.strip()) == (3, "o", "e")


async def test_the_docker_cli_reports_a_signalled_process_as_failed() -> None:
    code, _, _ = await DockerCli()(
        [sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"]
    )
    assert code != 0
    await asyncio.sleep(0)


def test_the_classes_satisfy_their_interfaces(tmp_path: Path) -> None:
    gate = _gate(FakeDocker(), tmp_path)
    assert isinstance(gate, EgressGateLifecycleInterface)
    assert isinstance(
        EngineContainerLauncher(gate, image="i", runner=FakeDocker()), EngineLauncherInterface
    )


async def test_two_projects_with_one_policy_cannot_reach_each_other(tmp_path: Path) -> None:
    """The same allow-list and image, different lifecycles: a run container is on its own
    project's network only, and that network is not the other project's."""
    docker = FakeDocker()
    one = EngineContainerLauncher(_gate(docker, tmp_path, "a.com"), image="j", runner=docker)
    two = EngineContainerLauncher(_gate(docker, tmp_path, "a.com"), image="j", runner=docker)
    a = await one.wrap(["e"], run_id="r1", worktree=tmp_path, env={})
    b = await two.wrap(["e"], run_id="r2", worktree=tmp_path, env={})
    nets = [next(x for x in argv if x.startswith("--network=")) for argv in (a, b)]
    assert nets[0] != nets[1]


async def test_stop_removes_the_gate_then_its_network(tmp_path: Path) -> None:
    docker = FakeDocker()
    gate = _gate(docker, tmp_path)
    await gate.ensure()
    docker.calls.clear()
    await gate.stop()
    assert [c[1:3] for c in docker.calls] == [["rm", "-f"], ["network", "rm"]]
    assert docker.calls[1][-1] == gate._network


async def test_a_network_that_cannot_be_created_stops_the_gate_from_starting(
    tmp_path: Path,
) -> None:
    docker = FakeDocker(exists=False)
    docker.fail.add("network")
    with pytest.raises(EgressGateError, match="network"):
        await _gate(docker, tmp_path).ensure()


async def test_podman_is_used_throughout_when_it_is_the_runtime(tmp_path: Path) -> None:
    docker = FakeDocker()
    gate = EgressGateLifecycle(
        EgressPolicy(), image="p", runner=docker, runtime="podman", gate_dir=tmp_path,
        sleep=_no_sleep, wait_seconds=2,
    )  # fmt: skip
    launcher = EngineContainerLauncher(gate, image="j", runner=docker, runtime="podman")
    argv = await launcher.wrap(["e"], run_id="r", worktree=tmp_path, env={})
    await launcher.kill("r")
    assert argv[0] == "podman"
    assert {call[0] for call in docker.calls} == {"podman"}


async def test_close_removes_every_run_container_and_the_gate(tmp_path: Path) -> None:
    docker = FakeDocker()
    gate = _gate(docker, tmp_path)
    launcher = EngineContainerLauncher(gate, image="j", runner=docker)
    await launcher.wrap(["e"], run_id="a", worktree=tmp_path, env={})
    await launcher.wrap(["e"], run_id="b", worktree=tmp_path, env={})
    await launcher.kill("a")
    docker.calls.clear()
    await launcher.close()
    removed = [c[-1] for c in docker.calls if c[1:3] == ["rm", "-f"]]
    assert removed == ["vibey-run-b", gate._name]


async def test_close_never_raises_even_when_docker_does(tmp_path: Path) -> None:
    async def broken(argv: list[str]) -> tuple[int, str, str]:
        raise OSError("docker is gone")

    gate = EgressGateLifecycle(EgressPolicy(), image="p", runner=broken, gate_dir=tmp_path)
    launcher = EngineContainerLauncher(gate, image="j", runner=broken)
    launcher._runs.add("x")
    await launcher.close()
    assert launcher._runs == set(), "the run is forgotten even though docker failed"


async def test_close_all_closes_every_launcher_in_the_process(tmp_path: Path) -> None:
    from vibey.infrastructure.engine.services.engine_container_launcher import (
        EngineContainerLauncher,
    )

    EngineContainerLauncher._launchers.clear()
    docker = FakeDocker()
    one = EngineContainerLauncher(_gate(docker, tmp_path), image="j", runner=docker)
    two = EngineContainerLauncher(_gate(docker, tmp_path, "a.com"), image="j", runner=docker)
    await one.wrap(["e"], run_id="a", worktree=tmp_path, env={})
    assert await EngineContainerLauncher.close_all() == 2
    assert EngineContainerLauncher._launchers == []
    assert await EngineContainerLauncher.close_all() == 0
    assert two._runs == set()


def test_the_runtime_is_the_one_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    import shutil

    from vibey.infrastructure.engine.services.oci_container_executor import OciContainerExecutor

    for present, expected in (({"docker"}, "docker"), ({"podman"}, "podman"), (set(), "docker")):
        monkeypatch.setattr(
            shutil, "which", lambda name, present=present: name if name in present else None
        )
        assert OciContainerExecutor.detect_runtime() == expected


# --- orphans of a worker that was killed outright ---------------------------------------------


class _Daemon:
    """A daemon holding labelled containers and networks: `ps`/`network ls` list them and
    `rm`/`network rm` remove them, recording what was removed."""

    def __init__(self, containers: dict[str, str], networks: dict[str, str]) -> None:
        self.containers, self.networks = dict(containers), dict(networks)
        self.removed: list[str] = []
        self.fail: set[str] = set()
        self.raise_on: str | None = None

    async def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        verb = argv[1]
        if self.raise_on == verb:
            raise OSError("socket gone")
        if verb in self.fail:
            return 1, "", "boom"
        if verb == "ps":
            return 0, "".join(f"{i} {o}\n" for i, o in self.containers.items()) + "\n", ""
        if argv[1:3] == ["network", "ls"]:
            return 0, "".join(f"{n} {o}\n" for n, o in self.networks.items()), ""
        if argv[1:3] == ["network", "rm"]:
            self.removed.append(f"network:{argv[-1]}")
            self.networks.pop(argv[-1], None)
            return 0, "", ""
        if verb == "rm":
            self.removed.append(f"container:{argv[-1]}")
            self.containers.pop(argv[-1], None)
            return 0, "", ""
        return 0, "", ""


def _reaper(daemon: _Daemon, alive: set[int]):  # type: ignore[no-untyped-def]
    from vibey.infrastructure.engine.services.orphan_reaper import OrphanReaper

    return OrphanReaper(daemon, runtime="docker", alive=lambda pid: pid in alive)


async def test_only_resources_of_dead_workers_are_removed_containers_before_networks() -> None:
    daemon = _Daemon(
        {"c-dead": "111", "c-live": "222", "c-odd": "not-a-pid", "c-none": ""},
        {"net-dead": "111", "net-live": "222"},
    )
    assert await _reaper(daemon, {222}).reap() == 2
    assert daemon.removed == ["container:c-dead", "network:net-dead"]


async def test_a_failed_removal_is_reported_and_the_rest_still_go() -> None:
    daemon = _Daemon({"a": "1", "b": "1"}, {})
    original = daemon.__call__
    seen: list[str] = []

    async def flaky(argv: list[str]) -> tuple[int, str, str]:
        if argv[1] == "rm" and argv[-1] == "a":
            return 1, "", "in use"
        if argv[1] == "rm" and argv[-1] == "b":
            seen.append("b")
        return await original(argv)

    from vibey.infrastructure.engine.services.orphan_reaper import OrphanReaper

    assert await OrphanReaper(flaky, alive=lambda _: False).reap() == 1
    assert seen == ["b"]


async def test_a_listing_that_fails_or_raises_removes_nothing_and_never_raises() -> None:
    failing = _Daemon({"a": "1"}, {"n": "1"})
    failing.fail = {"ps", "network"}
    assert await _reaper(failing, set()).reap() == 0
    raising = _Daemon({"a": "1"}, {"n": "1"})
    raising.raise_on = "ps"
    assert await _reaper(raising, set()).reap() == 1  # the network listing still ran


async def test_a_removal_that_raises_is_skipped() -> None:
    daemon = _Daemon({"a": "1"}, {})

    async def explodes(argv: list[str]) -> tuple[int, str, str]:
        if argv[1] == "rm":
            raise OSError("gone")
        return await daemon(argv)

    from vibey.infrastructure.engine.services.orphan_reaper import OrphanReaper

    assert await OrphanReaper(explodes, alive=lambda _: False).reap() == 0


def test_a_process_that_exists_is_alive_and_one_that_does_not_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os

    from vibey.infrastructure.engine.services.orphan_reaper import OrphanReaper

    assert OrphanReaper._process_exists(os.getpid())

    def kill(pid: int, sig: int) -> None:
        raise {1: ProcessLookupError, 2: PermissionError}[pid]()

    monkeypatch.setattr(os, "kill", kill)
    assert OrphanReaper._process_exists(1) is False
    assert OrphanReaper._process_exists(2) is True


async def test_every_resource_a_worker_creates_is_labelled_with_its_owner(
    tmp_path: Path,
) -> None:
    import os

    docker = FakeDocker(exists=False)
    gate = _gate(docker, tmp_path)
    launcher = EngineContainerLauncher(gate, image="j", runner=docker)
    argv = await launcher.wrap(["e"], run_id="r", worktree=tmp_path, env={})
    owner = f"vibey-owner={os.getpid()}"
    assert owner in argv
    created = next(c for c in docker.calls if c[1:3] == ["network", "create"])
    assert owner in created
    gate_run = next(c for c in docker.calls if c[1] == "run" and "-d" in c)
    assert owner in gate_run


async def test_reap_all_orphans_asks_each_runtime_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from vibey.infrastructure.engine.services.engine_container_launcher import (
        EngineContainerLauncher,
    )

    EngineContainerLauncher._launchers.clear()
    docker = _Daemon({"a": "1"}, {})
    one = EngineContainerLauncher(_gate(FakeDocker(), Path("/tmp")), image="j", runner=docker)
    EngineContainerLauncher(_gate(FakeDocker(), Path("/tmp")), image="j", runner=docker)
    monkeypatch.setattr(
        "vibey.infrastructure.engine.services.orphan_reaper.OrphanReaper._process_exists",
        staticmethod(lambda pid: False),
    )
    assert await EngineContainerLauncher.reap_all_orphans() == 1
    assert docker.removed == ["container:a"]
    assert await one.reap_orphans() == 0
    EngineContainerLauncher._launchers.clear()
