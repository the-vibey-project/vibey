# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the driver's handoff brief (ADR-0070).

Mirrors `vibey/domain/driver_brief.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_mode import GateMode
    from vibey.domain.engine.models.gate_result import GateResult


@runtime_checkable
class DriverGateInterface(Protocol):
    """Verifies a driver brief against the transcript digest read now. Pure."""

    def verify(
        self, brief: Any, *, digest_now: str | None, mode: GateMode, attempts: int
    ) -> GateResult: ...
