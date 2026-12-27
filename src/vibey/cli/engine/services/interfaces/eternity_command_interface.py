# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey eternity`, and the worker's way to the host's ETERNITY gate (#1178)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.host_eternity_gate_interface import (
    HostEternityGateInterface,
)


@runtime_checkable
class EternityCommandInterface(Protocol):
    def gate(self, *, force: bool = False) -> HostEternityGateInterface | None:
        """The host's gate, or None while ETERNITY is off."""
        ...

    def status(self) -> list[str]:
        """What `vibey eternity` prints."""
        ...

    def doctor_section(self) -> Callable[[], tuple[list[str], bool]] | None:
        """`vibey doctor`'s lines, or None while ETERNITY is off."""
        ...
