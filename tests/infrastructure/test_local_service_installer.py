# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The adapter that lets a local-service class join the install stack."""

from dataclasses import dataclass, field

import pytest

from vibey.application.engine.services.interfaces.dependency_installer_interface import (
    DependencyInstallerInterface,
)
from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.infrastructure.engine.models.postgres_command_result import PostgresCommandResult
from vibey.infrastructure.engine.services.interfaces.local_service_install_result_like_interface import (
    LocalServiceInstallResultLikeInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_service_installer_interface import (
    LocalServiceInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_service_like_interface import (
    LocalServiceLikeInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_service_status_like_interface import (
    LocalServiceStatusLikeInterface,
)
from vibey.infrastructure.engine.services.local_service_installer import LocalServiceInstaller
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService


@dataclass(frozen=True)
class FakeStatus:
    ready: bool
    installed: bool
    detail: str


@dataclass(frozen=True)
class FakeResult:
    ok: bool
    changed: bool
    detail: str
    status: FakeStatus = FakeStatus(False, False, "")


@dataclass
class FakeService:
    status_value: FakeStatus = FakeStatus(True, True, "ready")
    install_value: FakeResult = FakeResult(True, False, "installed")
    calls: list[str] = field(default_factory=list)

    def status(self) -> FakeStatus:
        self.calls.append("status")
        return self.status_value

    def install(self) -> FakeResult:
        self.calls.append("install")
        return self.install_value


def _adapter(service: FakeService) -> LocalServiceInstaller:
    return LocalServiceInstaller("postgres", "PostgreSQL", service)


@pytest.mark.parametrize(
    ("status", "state", "fix"),
    [
        (FakeStatus(True, True, "17 running"), DependencyState.READY, ""),
        (FakeStatus(False, False, "no client tools"), DependencyState.MISSING, "fix"),
        (FakeStatus(False, True, "installed, not running"), DependencyState.STOPPED, "fix"),
    ],
)
def test_check_maps_ready_missing_and_stopped(
    status: FakeStatus, state: DependencyState, fix: str
) -> None:
    report = _adapter(FakeService(status_value=status)).check()
    assert report == DependencyReport(
        "postgres",
        state,
        status.detail,
        fix="vibey install --only postgres" if fix else "",
    )


def test_install_maps_success_and_failure_and_keeps_changed() -> None:
    ok = _adapter(FakeService(install_value=FakeResult(True, True, "installed 17"))).install()
    assert ok == DependencyReport("postgres", DependencyState.READY, "installed 17", changed=True)
    failed = _adapter(FakeService(install_value=FakeResult(False, False, "no brew"))).install()
    assert failed == DependencyReport(
        "postgres",
        DependencyState.FAILED,
        "no brew",
        changed=False,
        fix="vibey install --only postgres",
    )
    partial = _adapter(FakeService(install_value=FakeResult(False, True, "half done"))).install()
    assert partial.changed is True and partial.state is DependencyState.FAILED


def test_check_does_not_install() -> None:
    service = FakeService()
    adapter = _adapter(service)
    adapter.check()
    assert service.calls == ["status"]
    adapter.install()
    assert service.calls == ["status", "install"]


def test_adapts_a_real_postgres_local_service_without_running_commands() -> None:
    ran: list[tuple[str, ...]] = []

    def runner(command: tuple[str, ...], **_: object) -> PostgresCommandResult:
        ran.append(command)
        return PostgresCommandResult(1)

    service = PostgresLocalService(
        command_runner=runner, which=lambda _name: None, platform="linux"
    )
    report = LocalServiceInstaller("postgres", "PostgreSQL", service).check()
    assert report.state is DependencyState.MISSING
    assert report.fix == "vibey install --only postgres"
    assert ran == []


def test_adapter_and_postgres_satisfy_the_protocols() -> None:
    adapter = _adapter(FakeService())
    assert isinstance(adapter, DependencyInstallerInterface)
    assert isinstance(adapter, LocalServiceInstallerInterface)
    assert adapter.key == "postgres" and adapter.title == "PostgreSQL"
    postgres = PostgresLocalService(which=lambda _name: None, platform="linux")
    assert isinstance(postgres, LocalServiceLikeInterface)
    status = postgres.status()
    assert isinstance(status, LocalServiceStatusLikeInterface)
    assert isinstance(FakeResult(True, False, ""), LocalServiceInstallResultLikeInterface)
