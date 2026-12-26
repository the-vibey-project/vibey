# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Route a pytest run through the test harness (sub-doctrine 8.e, ADR-0045 sections 10 and 15,
issue #460). This build ships `locked`: one test run at a time on the machine."""

import asyncio
import os
import sys
from collections.abc import Callable, Mapping, MutableMapping
from pathlib import Path
from typing import ClassVar, TextIO

import pytest

from vibey.cli.engine.services.interfaces.pytest_harness_route_interface import (
    PytestHarnessRouteInterface,
)
from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.machine_lock import MachineLock
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings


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

    def __init__(
        self,
        environ: MutableMapping[str, str] | None = None,
        *,
        settings_loader: Callable[[Mapping[str, str]], TestHarnessSettings] | None = None,
        lock_factory: Callable[[Path], MachineLockInterface] | None = None,
        stderr: TextIO | None = None,
    ) -> None:
        self._environ = os.environ if environ is None else environ
        self._settings_loader = settings_loader or (
            lambda env: TestHarnessSettings.from_sources(None, env)
        )
        self._lock_factory = lock_factory or MachineLock
        self._stderr = stderr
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
        raise pytest.UsageError(
            "vibey_harness_route = queue is not available in this build; use off or locked"
        )

    def _locked(self, config: pytest.Config) -> int | None:
        try:
            settings = self._settings_loader(self._environ)
        except ValueError as exc:
            raise pytest.UsageError(str(exc)) from exc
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
            self._say(
                f"no writable state_dir {settings.state_dir} ({exc.strerror or exc}); "
                "running directly (not serialised, not recorded)"
            )
            self._environ[self.MARKER] = f"direct-{os.getpid()}"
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
