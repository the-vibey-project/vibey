# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Route a pytest run through the test harness (sub-doctrine 8.e, ADR-0045 sections 10 and 15,
issues #460 and #465).

`locked` takes the machine's lock and lets pytest run here. `queue` hands the run to the harness
and replaces the pytest run with its answer."""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Callable, Mapping, MutableMapping
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, TextIO

import pytest

from vibey.cli.engine.services.harness_prerequisites import HarnessPrerequisites
from vibey.cli.engine.services.interfaces.harness_prerequisites_interface import (
    HarnessPrerequisitesInterface,
)
from vibey.cli.engine.services.interfaces.pytest_harness_route_interface import (
    PytestHarnessRouteInterface,
)
from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.machine_lock import MachineLock
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings

if TYPE_CHECKING:
    # The composition is imported when a run asks for the queue: pytest loads this module in
    # every project vibey is installed in.
    from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
        HarnessCompositionInterface,
    )
    from vibey.domain.engine.models.test_run_result import TestRunResult


class PytestHarnessRoute(PytestHarnessRouteInterface):
    INI_NAME: ClassVar[str] = "vibey_harness_route"
    PASS_THROUGH: ClassVar[frozenset[str]] = frozenset(
        {
            "--help",
            "-h",
            "--version",
            "-V",
            "--fixtures",
            "--fixtures-per-test",
            "--markers",
            "--collect-only",
            "--co",
        }
    )
    MARKER: ClassVar[str] = "VIBEY_HARNESS_RUN"
    OVERRIDE: ClassVar[str] = "VIBEY_HARNESS_ROUTE"
    TEMPFAIL: ClassVar[int] = 75
    BROKEN: ClassVar[int] = 3
    FRESH: ClassVar[str] = "VIBEY_HARNESS_FRESH"

    def __init__(
        self,
        environ: MutableMapping[str, str] | None = None,
        *,
        settings_loader: Callable[[Mapping[str, str]], TestHarnessSettings] | None = None,
        lock_factory: Callable[[Path], MachineLockInterface] | None = None,
        stderr: TextIO | None = None,
        stdout: TextIO | None = None,
        composition_factory: Callable[
            [Mapping[str, str], pytest.Config], HarnessCompositionInterface
        ]
        | None = None,
        prerequisites: HarnessPrerequisitesInterface | None = None,
    ) -> None:
        self._environ = os.environ if environ is None else environ
        self._settings_loader = settings_loader or (
            lambda env: TestHarnessSettings.from_sources(None, env)
        )
        self._lock_factory = lock_factory or MachineLock
        self._stderr = stderr
        self._stdout = stdout
        self._composition_factory = composition_factory or self.compose
        self._prerequisites = prerequisites or HarnessPrerequisites()
        self._hold: object | None = None

    def mode(self, config: pytest.Config) -> TestRouteMode:
        text = self._environ.get(self.OVERRIDE, "").strip() or str(config.getini(self.INI_NAME))
        try:
            return TestRouteMode.parse(text)
        except ValueError as exc:
            raise pytest.UsageError(str(exc)) from exc

    def pytest_cmdline_main(self, config: pytest.Config) -> int | None:
        if self.MARKER in self._environ:
            return None
        if self.PASS_THROUGH.intersection(config.invocation_params.args):
            return None
        mode = self.mode(config)
        if mode is TestRouteMode.OFF:
            forced = self._environ.get(self.OVERRIDE, "").strip()
            if forced and str(config.getini(self.INI_NAME)).strip().lower() != "off":
                self._say(f"routing bypassed by {self.OVERRIDE}=off")
            return None
        if mode is TestRouteMode.LOCKED:
            return self._locked(config)
        return self._queued(config)

    def compose(
        self, environ: Mapping[str, str], config: pytest.Config
    ) -> HarnessCompositionInterface:
        """The harness for this project: its `vibey.toml`, when the root directory has one."""
        from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
        from vibey.infrastructure.engine.services.config_loader import ConfigLoader

        path = config.rootpath / "vibey.toml"
        if not path.exists():
            return HarnessComposition.from_sources(None, environ)
        loaded = ConfigLoader.load_config_from_path(path, environ)
        return HarnessComposition.from_sources(loaded, environ, config_path=path)

    def _direct(self, reason: str) -> None:
        self._say(f"{reason}; running directly (not serialised, not recorded)")
        self._environ[self.MARKER] = f"direct-{os.getpid()}"

    def _queued(self, config: pytest.Config) -> int | None:
        from vibey.cli.engine.services.harness_run_report import HarnessRunReport

        report = HarnessRunReport()
        try:
            composition = self._composition_factory(self._environ, config)
            reason = self._prerequisites.check(composition.settings)
            if reason is not None:
                self._direct(reason)
                return None
            result, announcement = asyncio.run(self._request(composition, config))
            stream = self._stdout if self._stdout is not None else sys.stdout
            stream.write(report.render(result, announcement=announcement) + "\n")
            stream.flush()
            return report.exit_code(result)
        except Exception as exc:  # any fault of the harness is named, with the way past it
            self._say(f"{exc}; bypass with {self.OVERRIDE}=off")
            return self.BROKEN

    async def _request(
        self, composition: HarnessCompositionInterface, config: pytest.Config
    ) -> tuple[TestRunResult, str | None]:
        try:
            client = await composition.client()
            result = await client.request(
                cwd=Path(config.invocation_params.dir),
                argv=tuple(config.invocation_params.args),
                gates=(),
                fresh=self._environ.get(self.FRESH) == "1",
                grant=False,
                environ=dict(self._environ),
            )
            return result, composition.announcement
        finally:
            await composition.aclose()

    def _locked(self, config: pytest.Config) -> int | None:
        try:
            settings = self._settings_loader(self._environ)
        except ValueError as exc:
            raise pytest.UsageError(str(exc)) from exc
        reason = self._prerequisites.check(settings)
        if reason is not None:
            self._direct(reason)
            return None
        lock = self._lock_factory(settings.lock_path)
        try:
            hold = asyncio.run(
                lock.acquire(
                    timeout_seconds=settings.wait_seconds,
                    holder={
                        "mode": "locked",
                        "cwd": str(config.invocation_params.dir),
                        "argv": list(config.invocation_params.args),
                    },
                )
            )
        except OSError as exc:
            # A missing prerequisite is not a broken harness (amendment A6).
            self._direct(f"no writable state_dir {settings.state_dir} ({exc.strerror or exc})")
            return None
        if hold is None:
            found = lock.holder()
            holder = (
                "an unknown process"
                if found is None
                else f"pid {found.get('pid')} since {found.get('since')}"
            )
            self._say(
                f"the machine's test lock is held by {holder}; waited "
                f"{settings.wait_seconds}s. Run the same command again, or bypass with "
                f"{self.OVERRIDE}=off."
            )
            return self.TEMPFAIL
        # Never released: the operating system frees the lock when this process exits.
        self._hold = hold
        self._environ[self.MARKER] = f"locked-{os.getpid()}"
        self._say("locked (one test run at a time on this machine)")
        return None

    def _say(self, message: str) -> None:
        stream = self._stderr if self._stderr is not None else sys.stderr
        stream.write(f"vibey test-harness: {message}\n")
        stream.flush()
