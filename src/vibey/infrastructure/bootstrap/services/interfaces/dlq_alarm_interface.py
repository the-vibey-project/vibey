# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DlqAlarm` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.sb_repo_protocol_interface import (
        SbRepoProtocolInterface,
    )


@runtime_checkable
class DlqAlarmInterface(Protocol):
    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...

    @staticmethod
    def check_dlq_growth_rate(
        service_bus_repo: SbRepoProtocolInterface,
        *,
        alert_threshold: int = ...,
        sample_window_minutes: int = ...,
    ) -> dict[str, int]:
        """Peek the DLQ, compare to the previous sample, alert on excessive growth."""
        ...
