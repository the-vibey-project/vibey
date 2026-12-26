# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the pytest route. Interfaces declare; they never consume."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PytestHarnessRouteInterface(Protocol):
    def mode(self, config: Any) -> Any:
        """The `TestRouteMode` this run is under."""
        ...

    def pytest_cmdline_main(self, config: Any) -> int | None:
        """None to let pytest run, or the exit code that replaces the run."""
        ...
