# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord


@runtime_checkable
class GateNoticeServiceInterface(Protocol):
    """Sends one notice about one gate and records what became of it."""

    async def deliver(
        self,
        gate: HumanGateRecord,
        *,
        notice: int,
        config: Mapping[str, object] | None,
        waited_seconds: float = ...,
    ) -> Any:
        """Never raises: a sink or store that fails is said at warning, and the notice
        comes back undeliverable. `config` is the project's stored configuration."""
        ...
