# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.gate_notice_store_interface import (
    GateNoticeStoreInterface,
)


@runtime_checkable
class PostgresGateNoticeStoreInterface(GateNoticeStoreInterface, Protocol):
    """Records each gate notice once per gate and notice number, fleet-wide."""
