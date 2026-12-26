# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A fixed machine load, counted (implements `MachineLoadReaderInterface`)."""

from vibey.domain.engine.models.machine_load import MachineLoad


class FixedMachineLoadReader:
    DEFAULT = MachineLoad(0.5, 0.4, 0.3, 8)

    def __init__(self, load: MachineLoad | None = DEFAULT) -> None:
        self._load = load
        self.reads = 0

    def read(self) -> MachineLoad | None:
        self.reads += 1
        return self._load
