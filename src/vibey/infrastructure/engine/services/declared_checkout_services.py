# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs `[gates] services_up`, `services_health` and `services_down` for one checkout.

The commands go through the gate runner, so they get the gates' environment and time
limit, and `VIBEY_SERVICE_SCOPE`: a name unique to the checkout, which a project uses to
give each its own database, container or port.
"""

import shlex
from pathlib import Path

from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.infrastructure.engine.services.git_checkout_setup import GitCheckoutSetup
from vibey.infrastructure.engine.services.interfaces.declared_checkout_services_interface import (
    DeclaredCheckoutServicesInterface,
)


class DeclaredCheckoutServices(DeclaredCheckoutServicesInterface):
    def __init__(self, gates: GateRunnerInterface, declared: DeclaredRunner) -> None:
        self._gates = gates
        self._declared = declared
        self._started = GitCheckoutSetup(gates)

    async def ensure(self, directory: Path) -> GateResult | None:
        up = self._declared.services_up
        health = self._declared.services_health
        if up and (failed := await self._started.ensure(directory, up)) is not None:
            return failed
        if not health:
            return None
        result = await self._run(health, directory)
        if result.returncode != 0 and up:
            # It was started earlier and has died since: start it once more.
            restarted = await self._run(up, directory)
            if restarted.returncode != 0:
                return restarted
            result = await self._run(health, directory)
        return result if result.returncode != 0 else None

    async def release(self, directory: Path) -> GateResult | None:
        down = self._declared.services_down
        if not down:
            return None
        result = await self._run(down, directory)
        return result if result.returncode != 0 else None

    async def _run(self, command: str, directory: Path) -> GateResult:
        return await self._gates.run(tuple(shlex.split(command)), cwd=directory)
