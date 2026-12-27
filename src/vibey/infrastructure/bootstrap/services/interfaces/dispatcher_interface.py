# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Dispatcher` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.alert_record import AlertRecord
    from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
    from vibey.infrastructure.bootstrap.services.interfaces.alert_sender_interface import (
        AlertSenderInterface,
    )


@runtime_checkable
class DispatcherInterface(Protocol):
    @staticmethod
    def register_dispatcher(
        sender: AlertSenderInterface, recipients: list[str] | None = ...
    ) -> None:
        """Wire the alerts module to a live sender. Idempotent."""
        ...

    @staticmethod
    def alert_dev_team(
        severity: AlertSeverity | str,
        subject: str,
        context: dict[str, Any] | None = ...,
        dedup_key: str | None = ...,
    ) -> None:
        """Emit a tiered alert. Best-effort — never raises."""
        ...

    @staticmethod
    def drain_pending_alerts() -> list[AlertRecord]:
        """Return and clear the pending-digest list. Used by daily digest builders."""
        ...

    @staticmethod
    def install_global_exception_hooks() -> None:
        """Wire ``sys.excepthook`` and the asyncio loop exception handler to fire CRITICAL alerts. Always chains to the previous handlers."""
        ...

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...
