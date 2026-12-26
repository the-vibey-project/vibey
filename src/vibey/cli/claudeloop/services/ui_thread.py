# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The daemon thread the `--stream-ui` screen runs in."""

from __future__ import annotations

import threading
from collections.abc import Callable

from vibey.cli.claudeloop.services.interfaces.ui_thread_interface import UiThreadInterface


class UiThread(UiThreadInterface):
    @staticmethod
    def start(target: Callable[[], None]) -> None:
        threading.Thread(target=target, daemon=True).start()
