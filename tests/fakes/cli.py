# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CLI's collaborators that reach outside the process, in memory (#426)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any
from uuid import UUID

from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
from vibey.application.engine.contracts.conformance_report import ConformanceReport
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.models.passwordless_reach_finding import (
    PasswordlessReachFinding,
)
from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.models.stop_plan import StopPlan
from vibey.infrastructure.engine.models.stop_report import StopReport
from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
    DatabaseSecurityChecksInterface,
)
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)


class FakePostgresLocalService(PostgresLocalServiceInterface):
    """A scripted local PostgreSQL: one status, and installs that are counted or refused."""

    def __init__(self, status: PostgresStatus | None = None) -> None:
        self._status = status or PostgresStatus(False, False, False, None, "not installed")
        self._refusal: str | None = None
        self.installs = 0

    def fail_install(self, detail: str) -> None:
        self._refusal = detail

    def status(self) -> PostgresStatus:
        return self._status

    def tool(self, name: str) -> str | None:
        return f"/fake/bin/{name}" if self._status.installed else None

    def package_manager(self) -> str | None:
        return "fake" if self._status.installed else None

    def install(self) -> PostgresInstallResult:
        self.installs += 1
        refusal = self._refusal
        return PostgresInstallResult(
            ok=refusal is None,
            changed=refusal is None,
            detail="installed" if refusal is None else refusal,
            status=self._status,
            commands=(),
        )


class RecordingTuiApp:
    """Stands in for both TUI apps: called like the class, records how, and runs nothing.

    A `state_fetcher` it was given is awaited once by `run_async`, as a live screen would.
    """

    def __init__(self) -> None:
        self.kwargs: list[dict[str, object]] = []
        self.runs = 0

    def __call__(self, **kwargs: object) -> RecordingTuiApp:
        self.kwargs.append(kwargs)
        return self

    async def run_async(self) -> None:
        self.runs += 1
        fetch: object = self.kwargs[-1].get("state_fetcher") if self.kwargs else None
        if callable(fetch):
            await fetch()


class RecordingOperatorRunner:
    def __init__(self) -> None:
        self.namespaces: list[str | None] = []

    def __call__(self, *, namespace: str | None) -> None:
        self.namespaces.append(namespace)


class InstantSleep:
    """Returns at once, after whatever the test wants to happen during the wait."""

    def __init__(self, meanwhile: Callable[[], Awaitable[None]] | None = None) -> None:
        self._meanwhile = meanwhile
        self.durations: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.durations.append(seconds)
        if self._meanwhile is not None:
            await self._meanwhile()


class FakeSigtermLatch:
    def __init__(self, *, fired: bool = False) -> None:
        self._fired = fired
        self.releases = 0

    @property
    def fired(self) -> bool:
        return self._fired

    def arm(self) -> bool:
        return True

    def release(self) -> None:
        self.releases += 1


class PreflightedEngine:
    """An engine adapter whose preflight answers from `preflights`; everything else is the
    real adapter's, so a run still goes where it would."""

    def __init__(self, inner: EngineAdapterInterface, preflights: ScriptedPreflights) -> None:
        self.inner = inner
        self._preflights = preflights

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    async def preflight(self) -> PreflightResult:
        return self._preflights.answer(self.inner)


class ScriptedPreflights:
    """The `engine_adapter` seam: every preflight returns `result`, and records the engine,
    its doctor arguments and the environment its probes would have been started with."""

    def __init__(self, result: PreflightResult | None = None) -> None:
        self.result = result or PreflightResult(installed=True, version="1.0.0", auth_ok=True)
        self.probed: dict[str, dict[str, str]] = {}
        self.arguments: list[tuple[str, ...]] = []

    def wrap(self, adapter: EngineAdapterInterface) -> EngineAdapterInterface:
        return PreflightedEngine(adapter, self)

    def answer(self, adapter: Any) -> PreflightResult:
        engine = adapter.descriptor.engine_id.value
        self.arguments.append((engine, *getattr(adapter.descriptor, "doctor_args", ())))
        environment = getattr(adapter, "_engine_environment", None)
        self.probed[engine] = {} if environment is None else environment()
        return self.result


class ScriptedConformance:
    """The `conformance` seam: reports the named checks for whichever engine was asked."""

    def __init__(self, *checks: ConformanceCheckResult) -> None:
        self._checks = checks or (ConformanceCheckResult(name="binary", ok=True),)
        self.calls: list[dict[str, Any]] = []
        self.environments: dict[str, dict[str, str]] = {}

    async def __call__(self, adapter: Any, **kwargs: Any) -> ConformanceReport:
        engine = adapter.descriptor.engine_id
        self.calls.append(kwargs)
        environment = getattr(adapter, "_engine_environment", None)
        self.environments[engine.value] = {} if environment is None else environment()
        return ConformanceReport(engine_id=engine, checks=self._checks)


class ScriptedSweep:
    """The worker's `--auto-answer` or `--auto-accept-design` sweep: one report, or one
    failure, every time. Calling it stands in for building it."""

    def __init__(self, outcome: object) -> None:
        self._outcome = outcome
        self.built = 0
        self.scopes: list[UUID | None] = []

    def __call__(self, **collaborators: object) -> ScriptedSweep:
        self.built += 1
        return self

    async def run(self, project_id: UUID | None = None) -> Any:
        self.scopes.append(project_id)
        if isinstance(self._outcome, BaseException):
            raise self._outcome
        return self._outcome


class FailingDoctorSection:
    """A supervisor or host-health doctor with one failing line."""

    def __init__(self, line: str) -> None:
        self._line = line

    def doctor_lines(self) -> tuple[list[str], bool]:
        return [self._line], False


class ScriptedResidency:
    def __init__(self, line: str = "ollama   WARN: sentinel residency line") -> None:
        self._line = line
        self.asked = 0

    async def line(self, environ: Mapping[str, str]) -> str:
        self.asked += 1
        return self._line


class ScriptedDatabaseCheck:
    """A database that answers: the `database` verdict, and both guard checks passing."""

    async def run(
        self,
        dsn: str,
        migrations_dir: Path | None,
        *,
        security: DatabaseSecurityChecksInterface | None = None,
    ) -> tuple[ClusterCheck, ...]:
        return (
            ClusterCheck("database", True, "scripted"),
            ClusterCheck("ledger-guard", True, "scripted"),
            ClusterCheck("local-auth", True, "scripted"),
        )


class ScriptedReachProbe:
    def __init__(self, finding: PasswordlessReachFinding) -> None:
        self._finding = finding
        self.probed: list[str] = []

    def endpoints(self, dsn: str) -> tuple[tuple[str, int], ...]:
        return (("127.0.0.1", 5432),)

    def roles(self, dsn: str) -> tuple[str, ...]:
        return ("vibey",)

    def database(self, dsn: str) -> str:
        return "vibey"

    async def probe(self, dsn: str) -> PasswordlessReachFinding:
        self.probed.append(dsn)
        return self._finding


class FakeWorkerStopper:
    def __init__(self, *, survivors: tuple[int, ...] = (), workers: bool = True) -> None:
        row = ProcessInfo(pid=4242, ppid=1, uid=501, state="S", argv=("vibey", "worker"))
        self._plan = StopPlan((row,) if workers else (), ())
        self._report = StopReport(
            terminated=() if survivors else (4242,), killed=(), survivors=survivors
        )
        self.stopped = False

    def plan(self, project_id: str | None = None, *, include_shared: bool = False) -> StopPlan:
        return self._plan

    def stop(self, plan: StopPlan, *, grace_seconds: float) -> StopReport:
        self.stopped = True
        return self._report


class FailingReapJobs:
    """A job repository whose lease reap fails; every other call is the real one's."""

    def __init__(self, inner: object, message: str) -> None:
        self._inner = inner
        self._message = message

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    async def reap(self) -> int:
        raise RuntimeError(self._message)


class FailingHousekeeping:
    """A queue reaper, gate reminder or gate timeout sweep that fails whenever it is due."""

    def __init__(self, message: str) -> None:
        self._message = message

    async def run_if_due(self, *scope: object) -> None:
        raise RuntimeError(self._message)


class PassingDatabaseSecurity:
    """The `database_security` seam: both guard checks pass. Whether the local server takes
    a password-less login depends on the machine, and the real checks are tested on their
    own (tests/cli/test_doctor_database.py)."""

    async def run(self, conn: object, dsn: str) -> tuple[ClusterCheck, ...]:
        return (
            ClusterCheck("ledger-guard", True, "scripted"),
            ClusterCheck("local-auth", True, "scripted"),
        )
