# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The machine's load when a run starts and ends (issue #453, ADR-0045 section 9, 8.g)."""

import os
from collections.abc import Callable

from vibey.domain.engine.models.machine_load import MachineLoad
from vibey.infrastructure.engine.services.interfaces.machine_load_reader_interface import (
    MachineLoadReaderInterface,
)


class MachineLoadReader(MachineLoadReaderInterface):
    def __init__(
        self,
        *,
        loadavg: Callable[[], tuple[float, float, float]] = os.getloadavg,
        cpu_count: Callable[[], int | None] = os.cpu_count,
    ) -> None:
        self._loadavg = loadavg
        self._cpu_count = cpu_count

    def read(self) -> MachineLoad | None:
        """None when the load cannot be read; an unknown load is never guessed."""
        try:
            load1, load5, load15 = self._loadavg()
        except OSError:
            return None
        return MachineLoad(load1, load5, load15, cpu_count=self._cpu_count())
