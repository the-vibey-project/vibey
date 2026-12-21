# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable

from vibey.application.engine.contracts.postgres_install_outcome import PostgresInstallOutcome
from vibey.application.engine.contracts.postgres_readiness import PostgresReadiness
from vibey.infrastructure.engine.models._observed import _Observed
from vibey.infrastructure.engine.models.postgres_command_result import PostgresCommandResult
from vibey.infrastructure.engine.services.interfaces.acp_command_runner_interface import (
    AcpCommandRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.acp_postgres_installer_interface import (
    AcpPostgresInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)
from vibey.infrastructure.engine.services.postgres import Postgres
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService

type ServiceFactory = Callable[[Postgres.CommandRunner], PostgresLocalServiceInterface]


class AcpPostgresInstaller(AcpPostgresInstallerInterface):
    """Declared by `application/acp/interfaces/postgres_installer_interface.py`."""

    def __init__(
        self,
        runner: AcpCommandRunnerInterface,
        *,
        probe_runner: AcpCommandRunnerInterface | None = None,
        service: ServiceFactory = lambda run: PostgresLocalService(command_runner=run),
    ) -> None:
        self._runner = runner
        self._probe_runner = probe_runner or runner
        self._service = service

    def status(self) -> PostgresReadiness:
        service = self._service(self._observing(self._probe_runner, _Observed()))
        status = service.status()
        return PostgresReadiness(
            ready=status.ready, detail=status.detail, package_manager=service.package_manager()
        )

    def install(self) -> PostgresInstallOutcome:
        seen = _Observed()
        result = self._service(self._observing(self._runner, seen)).install()
        return PostgresInstallOutcome(
            ok=result.ok,
            detail=result.detail,
            needs_password=seen.refused and not result.ok,
            still_running=seen.unconfirmed and not result.ok,
        )

    @staticmethod
    def _observing(runner: AcpCommandRunnerInterface, seen: _Observed) -> Postgres.CommandRunner:
        def run(argv: tuple[str, ...]) -> PostgresCommandResult:
            result = runner(argv)
            seen.refused = seen.refused or runner.password_refused(argv, result)
            seen.unconfirmed = seen.unconfirmed or runner.still_running(result)
            return result

        return run
