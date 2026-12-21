# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@runtime_checkable
class DeliveryExhaustedGateInterface(Protocol):
    """The gate a lease reap raises when a job's attempts are spent."""

    def request(self, *, kind: str, verdict: Any) -> HumanGateRequest: ...
