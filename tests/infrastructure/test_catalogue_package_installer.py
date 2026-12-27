# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`CataloguePackageInstaller`: a declared recipe, installed once and then left alone (#678)."""

from __future__ import annotations

import pytest

from tests.fakes.host import FakeCommandExecutor, FakeTime
from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.domain.engine.models.host_os import HostOs
from vibey.domain.engine.models.host_recipe import HostRecipe
from vibey.domain.engine.models.installer_kind import InstallerKind
from vibey.domain.engine.models.package_source import PackageSource
from vibey.domain.engine.models.package_spec import PackageSpec
from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.models.service_manager import ServiceManager
from vibey.domain.engine.models.service_spec import ServiceSpec
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.infrastructure.engine.models.host_packages_command_result import (
    HostPackagesCommandResult,
)
from vibey.infrastructure.engine.services.catalogue_package_installer import (
    CataloguePackageInstaller,
)
from vibey.infrastructure.engine.services.host_package_runner import HostPackageRunner
from vibey.infrastructure.engine.services.host_service_runner import HostServiceRunner
from vibey.infrastructure.engine.services.interfaces.catalogue_package_installer_interface import (
    CataloguePackageInstallerInterface,
)

_OK = HostPackagesCommandResult(0)
_NO = HostPackagesCommandResult(1, stderr="boom")

_PROBE = ProbeSpec(("x", "ping"), timeout_seconds=4.0, timeout_hint="look at x")
_ARCH = HostRecipe(
    PackageSpec(PackageSource.PACMAN, ("x",), ("x",)),
    ServiceSpec(ServiceManager.SYSTEMD, "x"),
    _PROBE,
    post_install=(("x-init", "{user}"),),
)
_MACOS = HostRecipe(
    PackageSpec(PackageSource.BREW_FORMULA, ("x",), ("x",)),
    ServiceSpec(ServiceManager.BREW_SERVICES, "x"),
    _PROBE,
)
_PLAIN = HostRecipe(PackageSpec(PackageSource.PACMAN, ("x",), ("x",)))

_INSTALL = ("sudo", "pacman", "-S", "--needed", "--noconfirm", "x")
_STEP = ("sudo", "x-init", "alice")
_START = ("sudo", "systemctl", "enable", "--now", "x")


def _spec(arch: HostRecipe | None = _ARCH, macos: HostRecipe | None = _MACOS) -> DependencySpec:
    return DependencySpec(
        key="x",
        title="Xd",
        group="services",
        default=True,
        installer=InstallerKind.PACKAGE,
        arch=arch,
        macos=macos,
    )


def _installer(
    executor: FakeCommandExecutor, spec: DependencySpec, host: HostOs | None = HostOs.ARCH
) -> CataloguePackageInstaller:
    platform = "darwin" if host == HostOs.MACOS else "linux"
    release = "ID=arch\n" if host == HostOs.ARCH else "ID=debian\nPRETTY_NAME=Debian\n"
    packages = HostPackageRunner(
        executor, platform=platform, os_release=release, effective_uid=1000, user="alice"
    )
    time = FakeTime()
    services = HostServiceRunner(packages, executor, sleep=time.sleep, monotonic=time.monotonic)
    return CataloguePackageInstaller(spec, host, packages, services)


def _commands(executor: FakeCommandExecutor) -> list[tuple[str, ...]]:
    """What changed the host: everything but package queries and probes."""
    return [
        c
        for c in executor.calls
        if c[:2] != ("pacman", "-Q") and c[-1] != "ping" and c[:2] != ("brew", "list")
    ]


def _absent(**responses: list[HostPackagesCommandResult]) -> FakeCommandExecutor:
    return FakeCommandExecutor(
        on_path=("sudo", "brew"),
        responses={
            ("pacman", "-Q"): _NO,
            ("brew", "list"): _NO,
            ("x", "ping"): responses.get("ping", [_NO, _OK]),
        },
    )


@pytest.mark.parametrize(
    ("spec", "host", "on_path", "ping", "state", "detail"),
    [
        (
            _spec(arch=None),
            HostOs.ARCH,
            (),
            _OK,
            DependencyState.UNSUPPORTED,
            "Xd has no recipe for Arch Linux",
        ),
        (_spec(), None, (), _OK, DependencyState.UNSUPPORTED, "Xd has no recipe for Debian"),
        (_spec(), HostOs.ARCH, (), _OK, DependencyState.MISSING, "Xd is not installed"),
        (_spec(arch=_PLAIN), HostOs.ARCH, ("x",), _NO, DependencyState.READY, "Xd is installed"),
        (_spec(), HostOs.ARCH, ("x",), _OK, DependencyState.READY, "Xd is running"),
        (
            _spec(),
            HostOs.ARCH,
            ("x",),
            _NO,
            DependencyState.STOPPED,
            "Xd is installed but `x ping` does not answer",
        ),
    ],
)
def test_check_reports_each_state(
    spec: DependencySpec,
    host: HostOs | None,
    on_path: tuple[str, ...],
    ping: HostPackagesCommandResult,
    state: DependencyState,
    detail: str,
) -> None:
    executor = FakeCommandExecutor(
        on_path=on_path, responses={("pacman", "-Q"): _NO, ("x", "ping"): ping}
    )
    report = _installer(executor, spec, host).check()
    assert (report.state, report.detail, report.changed) == (state, detail, False)
    quiet = state in (DependencyState.READY, DependencyState.UNSUPPORTED)
    assert report.fix == ("" if quiet else "vibey install --only x")
    assert _commands(executor) == []


def test_install_on_arch_installs_runs_steps_starts_and_waits() -> None:
    executor = _absent(ping=[_NO, _NO, _OK])
    report = _installer(executor, _spec()).install()
    assert (report.state, report.changed) == (DependencyState.READY, True)
    assert report.detail == "Xd is installed and running"
    assert _commands(executor) == [_INSTALL, _STEP, _START]
    assert executor.calls[-1] == ("x", "ping")


def test_install_on_macos_uses_brew_and_brew_services() -> None:
    executor = _absent()
    report = _installer(executor, _spec(), HostOs.MACOS).install()
    assert report.state == DependencyState.READY
    assert _commands(executor) == [("brew", "install", "x"), ("brew", "services", "start", "x")]


def test_install_without_a_probe_starts_the_service_and_does_not_wait() -> None:
    recipe = HostRecipe(
        PackageSpec(PackageSource.PACMAN, ("x",), ("x",)),
        ServiceSpec(ServiceManager.SYSTEMD, "x"),
    )
    executor = _absent()
    report = _installer(executor, _spec(arch=recipe)).install()
    assert (report.state, report.detail) == (DependencyState.READY, "Xd is installed")
    assert _commands(executor) == [_INSTALL, _START]


def test_install_of_a_stopped_daemon_that_answers_late_does_not_restart_it() -> None:
    executor = FakeCommandExecutor(on_path=("sudo", "x"), responses={("x", "ping"): [_NO, _OK]})
    report = _installer(executor, _spec()).install()
    assert report.state == DependencyState.READY
    assert _commands(executor) == [_STEP]


def test_install_of_a_ready_dependency_changes_nothing() -> None:
    executor = FakeCommandExecutor(on_path=("x",))
    report = _installer(executor, _spec()).install()
    assert (report.state, report.changed) == (DependencyState.READY, False)
    assert report.detail == "Xd is running; nothing to do"
    assert _commands(executor) == []


def test_install_replayed_after_success_runs_no_install_command() -> None:
    executor = _absent()
    installer = _installer(executor, _spec())
    assert installer.install().state == DependencyState.READY
    executor.on_path = ("sudo", "brew", "x")
    before = _commands(executor)
    again = installer.install()
    assert (again.state, again.changed) == (DependencyState.READY, False)
    assert _commands(executor) == before


@pytest.mark.parametrize(
    ("failing", "detail", "changed"),
    [
        (_INSTALL, "pacman could not install x: boom", True),
        (_STEP, "`x-init alice` failed: boom", True),
        (_START, "could not start x: boom", True),
        (("x", "ping"), "Xd did not answer `x ping` within 4 s; look at x", True),
    ],
)
def test_install_reports_each_failing_step(
    failing: tuple[str, ...], detail: str, changed: bool
) -> None:
    executor = FakeCommandExecutor(
        on_path=("sudo",),
        responses={("pacman", "-Q"): _NO, ("x", "ping"): [_NO, _OK], failing: _NO},
    )
    report = _installer(executor, _spec()).install()
    assert (report.state, report.detail, report.changed) == (
        DependencyState.FAILED,
        detail,
        changed,
    )
    assert report.fix == "vibey install --only x"


def test_a_timeout_without_a_hint_says_only_what_was_waited_for() -> None:
    recipe = HostRecipe(
        PackageSpec(PackageSource.PACMAN, ("x",), ("x",)),
        probe=ProbeSpec(("x", "ping"), timeout_seconds=0.0),
    )
    executor = FakeCommandExecutor(on_path=("x",), responses={("x", "ping"): _NO})
    report = _installer(executor, _spec(arch=recipe)).install()
    assert report.detail == "Xd did not answer `x ping` within 0 s"


def test_install_leaves_an_unsupported_host_alone() -> None:
    executor = FakeCommandExecutor(on_path=())
    report = _installer(executor, _spec(arch=None)).install()
    assert report.state == DependencyState.UNSUPPORTED
    assert executor.calls == []


def test_installer_satisfies_the_port() -> None:
    installer = _installer(FakeCommandExecutor(on_path=()), _spec())
    assert isinstance(installer, DependencyInstallerInterface)
    assert isinstance(installer, CataloguePackageInstallerInterface)
    assert installer.key == "x"


def _docker(executor: FakeCommandExecutor, host: HostOs) -> CataloguePackageInstaller:
    return _installer(executor, LocalStackCatalogue().get("docker"), host)


def test_docker_on_arch_installs_the_engine_and_waits_for_docker_info() -> None:
    executor = FakeCommandExecutor(
        on_path=("sudo",),
        responses={("pacman", "-Q"): _NO, ("sudo", "docker", "info"): [_NO, _NO, _OK]},
    )
    report = _docker(executor, HostOs.ARCH).install()
    assert (report.state, report.changed) == (DependencyState.READY, True)
    assert [c for c in executor.calls if c[0] != "pacman" and c[-1] != "info"] == [
        ("sudo", "pacman", "-S", "--needed", "--noconfirm", "docker", "docker-buildx"),
        ("sudo", "usermod", "-aG", "docker", "alice"),
        ("sudo", "systemctl", "enable", "--now", "docker"),
    ]
    assert executor.calls[-1] == ("sudo", "docker", "info")


def test_docker_on_macos_opens_docker_desktop_and_waits() -> None:
    executor = FakeCommandExecutor(
        on_path=("brew",),
        responses={("brew", "list"): _NO, ("docker", "info"): [_NO, _NO, _OK]},
    )
    report = _docker(executor, HostOs.MACOS).install()
    assert report.state == DependencyState.READY
    assert [c for c in executor.calls if c[-1] != "info" and c[:2] != ("brew", "list")] == [
        ("brew", "install", "--cask", "docker-desktop"),
        ("open", "-g", "-a", "Docker"),
    ]


def test_docker_desktop_timeout_names_the_agreement_window() -> None:
    executor = FakeCommandExecutor(on_path=("brew", "docker"), responses={("docker", "info"): _NO})
    report = _docker(executor, HostOs.MACOS).install()
    assert report.state == DependencyState.FAILED
    assert "within 180 s" in report.detail
    assert "accept its service agreement" in report.detail


def test_ready_docker_is_left_alone() -> None:
    executor = FakeCommandExecutor(on_path=("sudo", "docker"))
    report = _docker(executor, HostOs.ARCH).install()
    assert (report.state, report.changed) == (DependencyState.READY, False)
    assert executor.calls == [("sudo", "docker", "info")]


def _openstack(executor: FakeCommandExecutor, host: HostOs) -> CataloguePackageInstaller:
    linux = host is HostOs.ARCH
    packages = HostPackageRunner(
        executor,
        platform="linux" if linux else "darwin",
        os_release="ID=arch\n" if linux else "",
        effective_uid=1000,
        user="alice",
    )
    clock = FakeTime()
    services = HostServiceRunner(packages, executor, sleep=clock.sleep, monotonic=clock.monotonic)
    spec = LocalStackCatalogue().get("openstack-cli")
    return CataloguePackageInstaller(spec, host, packages, services)


def test_openstack_cli_on_arch_installs_the_client_and_the_heat_plugin() -> None:
    executor = FakeCommandExecutor(on_path=("pacman", "sudo"), responses={("pacman", "-Q"): _NO})
    report = _openstack(executor, HostOs.ARCH).install()
    assert (report.state, report.changed) == (DependencyState.READY, True)
    assert (
        "sudo",
        "pacman",
        "-S",
        "--needed",
        "--noconfirm",
        "python-openstackclient",
        "python-heatclient",
    ) in executor.calls
    assert not [c for c in executor.calls if c[0] in ("curl", "wget", "sh", "bash", "zsh")]


def test_openstack_cli_on_macos_installs_the_formula() -> None:
    executor = FakeCommandExecutor(
        on_path=("brew",), responses={("brew", "list", "--formula"): _NO}
    )
    report = _openstack(executor, HostOs.MACOS).install()
    assert report.state == DependencyState.READY
    assert ("brew", "install", "openstackclient") in executor.calls
