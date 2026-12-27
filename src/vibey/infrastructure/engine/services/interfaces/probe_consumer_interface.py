# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The probe consumer seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProbeConsumerInterface(Protocol):
    """Answers a loop's preflight probes (ADR-0046 §4)."""

    async def start(self) -> None:
        """Declare the probe queue and consume it."""
        ...

    async def stop(self) -> None:
        """Cancel the consumer."""
        ...
