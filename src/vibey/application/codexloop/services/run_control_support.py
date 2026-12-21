# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.application.codexloop.services.interfaces.run_control_support_interface import (
    RunControlSupportInterface,
)
from vibey.application.runners.services.interfaces.control_inbox_interface import (
    ControlInboxInterface,
)
from vibey.domain.codexloop.services.control_support import ControlSupport


class RunControlSupport(RunControlSupportInterface):
    """Use cases: enqueue operator control commands via a port."""

    @staticmethod
    def enqueue_control(
        inbox: ControlInboxInterface[ControlSupport.ControlCommand],
        command: ControlSupport.ControlCommand,
    ) -> Path:
        """Enqueue ``command`` and return the path written."""
        return inbox.enqueue(command)
