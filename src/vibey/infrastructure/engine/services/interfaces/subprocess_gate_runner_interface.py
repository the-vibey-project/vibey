# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.gate_programs_interface import (
    GateProgramsInterface,
)
from vibey.infrastructure.engine.services.interfaces.configurable_gate_runner_interface import (
    ConfigurableGateRunnerInterface,
)


@runtime_checkable
class SubprocessGateRunnerInterface(
    ConfigurableGateRunnerInterface, GateProgramsInterface, Protocol
):
    """The configurable subprocess gate adapter."""
