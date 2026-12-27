# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Throttle` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ThrottleInterface(Protocol):
    @staticmethod
    def should_notify_sender(
        sender_email: str,
        *,
        max_per_hour: int = ...,
        window_seconds: float = ...,
        counter_namespace: str = ...,
    ) -> bool:
        """Return True when the sender is allowed another notification."""
        ...

    @staticmethod
    def reset_sender_notification_throttle() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        ...
