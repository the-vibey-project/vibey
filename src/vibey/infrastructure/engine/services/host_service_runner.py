# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Start the daemons the local stack declares, and wait until they answer (#677).

The catalogue declares each daemon's `ServiceSpec`, `ProbeSpec` and post-install steps as data
(sub-doctrine 12.c); this executes them. Waiting is a bounded poll on an injected clock, so it
ends: a daemon that never answers is reported, never waited on for ever.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Final

from vibey.domain.engine.models.probe_spec import ProbeSpec
from vibey.domain.engine.models.service_manager import ServiceManager
from vibey.domain.engine.models.service_spec import ServiceSpec
from vibey.infrastructure.engine.models.host_packages_command_result import (
    HostPackagesCommandResult,
)
from vibey.infrastructure.engine.models.step_outcome import StepOutcome
from vibey.infrastructure.engine.services.interfaces.host_package_runner_interface import (
    HostPackageRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.host_service_runner_interface import (
    HostServiceRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_command_executor_interface import (
    SubprocessCommandExecutorInterface,
)


class HostServiceRunner(HostServiceRunnerInterface):
    """Declared by `HostServiceRunnerInterface`. The clock is a seam for tests."""

    PROBE_TIMEOUT_SECONDS: Final = 10.0

    START_TIMEOUT_SECONDS: Final = 120.0

    def __init__(
        self,
        packages: HostPackageRunnerInterface,
        executor: SubprocessCommandExecutorInterface,
        *,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        poll_seconds: float = 2.0,
    ) -> None:
        self._packages = packages
        self._executor = executor
        self._sleep = sleep
        self._monotonic = monotonic
        self._poll = poll_seconds

    def probe(self, spec: ProbeSpec) -> bool:
        argv = self._packages.privileged(spec.argv) if spec.privileged else spec.argv
        if argv is None:
            return False
        return self._executor.run(argv, timeout=self.PROBE_TIMEOUT_SECONDS).returncode == 0

    def start(self, spec: ServiceSpec) -> StepOutcome:
        name = spec.name
        argv: tuple[str, ...]
        if spec.manager == ServiceManager.SYSTEMD:
            privileged = self._packages.privileged(("systemctl", "enable", "--now", name))
            if privileged is None:
                return StepOutcome(False, False, f"starting {name} needs root or sudo")
            argv = privileged
        elif spec.manager == ServiceManager.BREW_SERVICES:
            argv = ("brew", "services", "start", name)
        else:
            argv = ("open", "-g", "-a", name)
        result = self._executor.run(argv, timeout=self.START_TIMEOUT_SECONDS)
        if result.returncode == 0:
            return StepOutcome(True, True, f"started {name}", (argv,))
        return StepOutcome(
            False, True, f"could not start {name}: {self._last_line(result)}", (argv,)
        )

    def wait_ready(self, spec: ProbeSpec) -> bool:
        deadline = self._monotonic() + spec.timeout_seconds
        while not self.probe(spec):
            if self._monotonic() >= deadline:
                return False
            self._sleep(self._poll)
        return True

    def run_steps(self, steps: tuple[tuple[str, ...], ...]) -> StepOutcome:
        if not steps:
            return StepOutcome(True, False, "no post-install steps")
        commands: list[tuple[str, ...]] = []
        for step in steps:
            filled = tuple(arg.replace("{user}", self._packages.user) for arg in step)
            shown = " ".join(filled)
            argv = self._packages.privileged(filled)
            if argv is None:
                return StepOutcome(
                    False, bool(commands), f"`{shown}` needs root or sudo", tuple(commands)
                )
            commands.append(argv)
            result = self._executor.run(argv, timeout=self.START_TIMEOUT_SECONDS)
            if result.returncode != 0:
                return StepOutcome(
                    False,
                    True,
                    f"`{shown}` failed: {self._last_line(result)}",
                    tuple(commands),
                )
        return StepOutcome(True, True, f"ran {len(steps)} post-install step(s)", tuple(commands))

    @staticmethod
    def _last_line(result: HostPackagesCommandResult) -> str:
        lines = [line for line in result.stderr.splitlines() if line.strip()]
        return lines[-1] if lines else f"exit {result.returncode}"
