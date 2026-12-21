# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CapacitySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CapacitySupportInterface(Protocol):
    @staticmethod
    def is_waitable(state: Any) -> bool:
        """Whether the run loop should ever schedule a wait/probe cycle for this state. AuthenticationFailed and BackendMisconfigured must abort outright: neither credentials nor a missing model are fixed by a clock."""
        ...
