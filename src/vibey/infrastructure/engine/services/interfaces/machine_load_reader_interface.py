# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the machine-load reading. Interfaces declare; they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MachineLoadReaderInterface(Protocol):
    def read(self) -> Any:
        """A `MachineLoad`, or None when it cannot be read."""
        ...
