# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.services.interfaces.null_notifier_interface import (
    NullNotifierInterface,
)


class _NullNotifier(NullNotifierInterface):
    def notify(self, message: str) -> None:
        del message
