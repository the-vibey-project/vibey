# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.session_sweep_report import SessionSweepReport


@runtime_checkable
class SessionRegistrySweepInterface(Protocol):
    """Removes the registry's expired entries."""

    def sweep(self) -> SessionSweepReport:
        """Removes every entry whose principal has expired by the wall clock's now (expiry is
        exclusive: at the expiry instant it has), and only those: a live entry is never removed,
        and an unreadable one is named and kept. Idempotent: a second sweep removes nothing the
        first did not. Raises `ValueError` for a clock that is not finite, and whatever the
        registry raises when it cannot be listed, having removed nothing."""
        ...
