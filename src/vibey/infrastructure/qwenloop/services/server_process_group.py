# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The operating system's answers about a server's process group."""

import os
from collections.abc import Callable

from vibey.infrastructure.qwenloop.services.interfaces.server_process_group_interface import (
    ServerProcessGroupInterface,
)


class ServerProcessGroup(ServerProcessGroupInterface):
    def __init__(
        self,
        *,
        kill: Callable[[int, int], None] = os.kill,
        killpg: Callable[[int, int], None] = os.killpg,
    ) -> None:
        self._kill = kill
        self._killpg = killpg

    def alive(self, pid: int) -> bool:
        try:
            self._kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def signal(self, pid: int, signum: int) -> None:
        self._killpg(pid, signum)
