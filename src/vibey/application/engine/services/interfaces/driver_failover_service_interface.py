# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.driver_outcome import DriverOutcome
    from vibey.application.engine.contracts.driver_signal import DriverSignal


@runtime_checkable
class DriverFailoverServiceInterface(Protocol):
    def fail_over(self, signal: DriverSignal) -> DriverOutcome: ...

    def probe(self, cwd: str) -> DriverOutcome: ...

    def status(self) -> Any: ...
