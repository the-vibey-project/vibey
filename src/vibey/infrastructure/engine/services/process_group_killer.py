# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os

from vibey.infrastructure.engine.services.interfaces.process_group_killer_interface import (
    ProcessGroupKillerInterface,
)


class ProcessGroupKiller(ProcessGroupKillerInterface):
    """Signals a whole process group."""

    def killpg(self, pid: int, sig: int) -> None:
        os.killpg(pid, sig)
