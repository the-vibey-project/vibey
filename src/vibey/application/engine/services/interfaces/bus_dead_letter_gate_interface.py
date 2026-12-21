# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@runtime_checkable
class BusDeadLetterGateInterface(Protocol):
    """The gate a parked dead letter carries."""

    def request(self, payload: Mapping[str, object], *, note: str = ...) -> HumanGateRequest:
        """What died, where and why, and the answers that settle it: `replay` only when
        the body is a whole JSON object, `dismiss` always."""
        ...
