# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The CLI's collaborators that reach outside the process, in memory (#426)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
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
