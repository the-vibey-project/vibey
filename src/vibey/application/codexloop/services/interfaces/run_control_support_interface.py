# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunControlSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.runners.services.interfaces.control_inbox_interface import (
        ControlInboxInterface,
    )


@runtime_checkable
class RunControlSupportInterface(Protocol):
    @staticmethod
    def enqueue_control(inbox: ControlInboxInterface[Any], command: Any) -> Path:
        """Enqueue ``command`` and return the path written."""
        ...
