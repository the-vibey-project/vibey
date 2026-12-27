# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `HostServiceRunner` offers: start a declared daemon, probe it, wait for it (#677)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.probe_spec import ProbeSpec
    from vibey.domain.engine.models.service_spec import ServiceSpec
    from vibey.infrastructure.engine.models.step_outcome import StepOutcome


@runtime_checkable
class HostServiceRunnerInterface(Protocol):
    def probe(self, spec: ProbeSpec) -> bool: ...

    def start(self, spec: ServiceSpec) -> StepOutcome: ...

    def wait_ready(self, spec: ProbeSpec) -> bool: ...

    def run_steps(self, steps: tuple[tuple[str, ...], ...]) -> StepOutcome: ...
