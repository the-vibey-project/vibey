# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The production operating-system calls behind the session lock."""

from __future__ import annotations

import os

from vibey.infrastructure.codexloop.services.interfaces.process_os_interface import (
    ProcessOsInterface,
)


class ProcessOs(ProcessOsInterface):
    def link(self, source: str, destination: str) -> None:
        os.link(source, destination)

    def kill(self, pid: int, signal: int) -> None:
        os.kill(pid, signal)
