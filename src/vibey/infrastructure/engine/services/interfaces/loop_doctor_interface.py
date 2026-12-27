# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loop doctor. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.loop_check import LoopCheck
    from vibey.infrastructure.engine.models.loop_doctor_report import LoopDoctorReport


@runtime_checkable
class LoopDoctorInterface(Protocol):
    """Checks the broker, each loop's router and each model's seat."""

    @property
    def loops(self) -> tuple[LoopCheck, ...]: ...

    @property
    def probe_cwd(self) -> str: ...

    async def check(self) -> LoopDoctorReport:
        """Read the bus and report; never raises for a broker that is down."""
        ...
