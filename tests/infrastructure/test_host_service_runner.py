# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`HostServiceRunner`: start declared daemons and wait until they answer (#677)."""

from __future__ import annotations

from tests.fakes.host import FakeCommandExecutor, FakeTime
from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.models.service_manager import ServiceManager
from vibey.domain.engine.models.service_spec import ServiceSpec
from vibey.infrastructure.engine.models.host_packages_command_result import (
    HostPackagesCommandResult,
)
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner
from vibey.infrastructure.engine.services.host_service_runner import HostServiceRunner
from vibey.infrastructure.engine.services.interfaces.host_service_runner_interface import (
    HostServiceRunnerInterface,
)

_FAILED = HostPackagesCommandResult(1, stderr="boom\nunit not found\n\n")


def _runner(
    executor: FakeCommandExecutor, *, uid: int = 1000, time: FakeTime | None = None
) -> HostServiceRunner:
    clock = time or FakeTime()
    packages = HostPackageRunner(
        executor, platform="linux", os_release="ID=arch\n", effective_uid=uid, user="alice"
    )
    return HostServiceRunner(packages, executor, sleep=clock.sleep, monotonic=clock.monotonic)


def test_start_systemd_unit_through_sudo() -> None:
    executor = FakeCommandExecutor(on_path=("sudo",))
    outcome = _runner(executor).start(ServiceSpec(ServiceManager.SYSTEMD, "ollama"))
    assert outcome.ok and outcome.changed
    assert outcome.detail == "started ollama"
    assert outcome.commands == (("sudo", "systemctl", "enable", "--now", "ollama"),)
    assert executor.calls == list(outcome.commands)


def test_start_systemd_unit_as_root_and_without_privilege() -> None:
    root = FakeCommandExecutor(on_path=())
    started = _runner(root, uid=0).start(ServiceSpec(ServiceManager.SYSTEMD, "ollama"))
    assert started.commands == (("systemctl", "enable", "--now", "ollama"),)

    nobody = FakeCommandExecutor(on_path=())
    refused = _runner(nobody).start(ServiceSpec(ServiceManager.SYSTEMD, "ollama"))
    assert (refused.ok, refused.changed) == (False, False)
    assert refused.detail == "starting ollama needs root or sudo"
    assert nobody.calls == []


def test_start_brew_service_and_macos_app() -> None:
    executor = FakeCommandExecutor(on_path=())
    runner = _runner(executor)
    brew = runner.start(ServiceSpec(ServiceManager.BREW_SERVICES, "ollama"))
    app = runner.start(ServiceSpec(ServiceManager.MACOS_APP, "Docker"))
    assert brew.ok and app.ok
    assert executor.calls == [
        ("brew", "services", "start", "ollama"),
        ("open", "-g", "-a", "Docker"),
    ]


def test_start_reports_a_failed_start() -> None:
    executor = FakeCommandExecutor(on_path=(), default=_FAILED)
    outcome = _runner(executor).start(ServiceSpec(ServiceManager.BREW_SERVICES, "ollama"))
    assert (outcome.ok, outcome.changed) == (False, True)
    assert outcome.detail == "could not start ollama: unit not found"
    assert outcome.commands == (("brew", "services", "start", "ollama"),)

    silent = FakeCommandExecutor(on_path=(), default=HostPackagesCommandResult(3))
    quiet = _runner(silent).start(ServiceSpec(ServiceManager.MACOS_APP, "Docker"))
    assert quiet.detail == "could not start Docker: exit 3"


def test_probe_runs_privileged_probes_through_sudo() -> None:
    executor = FakeCommandExecutor(on_path=("sudo",))
    runner = _runner(executor)
    assert runner.probe(ProbeSpec(("docker", "info"), privileged=True)) is True
    assert runner.probe(ProbeSpec(("ollama", "list"))) is True
    assert executor.calls == [("sudo", "docker", "info"), ("ollama", "list")]


def test_probe_is_false_on_failure_and_without_privilege() -> None:
    failing = FakeCommandExecutor(on_path=(), default=_FAILED)
    assert _runner(failing).probe(ProbeSpec(("ollama", "list"))) is False
    nobody = FakeCommandExecutor(on_path=())
    assert _runner(nobody).probe(ProbeSpec(("docker", "info"), privileged=True)) is False
    assert nobody.calls == []


def test_wait_ready_polls_until_the_probe_answers() -> None:
    executor = FakeCommandExecutor(
        on_path=(),
        responses={("ollama", "list"): [_FAILED, _FAILED, HostPackagesCommandResult(0)]},
    )
    time = FakeTime()
    assert _runner(executor, time=time).wait_ready(ProbeSpec(("ollama", "list"))) is True
    assert time.sleeps == [2.0, 2.0]


def test_wait_ready_gives_up_after_the_timeout() -> None:
    executor = FakeCommandExecutor(on_path=(), default=_FAILED)
    time = FakeTime()
    spec = ProbeSpec(("ollama", "list"), timeout_seconds=5.0)
    assert _runner(executor, time=time).wait_ready(spec) is False
    assert 5.0 <= time.now <= 7.0


def test_wait_ready_probes_once_even_with_a_zero_timeout() -> None:
    executor = FakeCommandExecutor(on_path=(), default=_FAILED)
    spec = ProbeSpec(("ollama", "list"), timeout_seconds=0.0)
    assert _runner(executor).wait_ready(spec) is False
    assert executor.calls == [("ollama", "list")]


def test_run_steps_substitutes_the_user_and_runs_privileged() -> None:
    executor = FakeCommandExecutor(on_path=("sudo",))
    outcome = _runner(executor).run_steps((("usermod", "-aG", "docker", "{user}"),))
    assert (outcome.ok, outcome.changed) == (True, True)
    assert outcome.detail == "ran 1 post-install step(s)"
    assert outcome.commands == (("sudo", "usermod", "-aG", "docker", "alice"),)


def test_run_steps_stops_at_the_first_failure_and_without_privilege() -> None:
    steps = (("first", "{user}"), ("second",), ("third",))
    executor = FakeCommandExecutor(on_path=("sudo",), responses={("sudo", "second"): _FAILED})
    outcome = _runner(executor).run_steps(steps)
    assert (outcome.ok, outcome.changed) == (False, True)
    assert outcome.detail == "`second` failed: unit not found"
    assert outcome.commands == (("sudo", "first", "alice"), ("sudo", "second"))
    assert executor.calls == list(outcome.commands)

    nobody = FakeCommandExecutor(on_path=())
    refused = _runner(nobody).run_steps(steps)
    assert (refused.ok, refused.changed) == (False, False)
    assert refused.detail == "`first alice` needs root or sudo"


def test_run_steps_with_no_steps_changes_nothing() -> None:
    executor = FakeCommandExecutor(on_path=())
    outcome = _runner(executor).run_steps(())
    assert (outcome.ok, outcome.changed, outcome.detail) == (True, False, "no post-install steps")
    assert executor.calls == []


def test_runner_satisfies_its_interface() -> None:
    assert isinstance(_runner(FakeCommandExecutor(on_path=())), HostServiceRunnerInterface)
