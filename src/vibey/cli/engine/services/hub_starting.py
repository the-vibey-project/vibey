# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.cli.engine.services.interfaces.hub_starting_interface import HubStartingInterface


@dataclass(frozen=True, slots=True)
class HubStarting(HubStartingInterface):
    """A hub holding the lock that has not yet replaced an earlier hub's record. A value type."""

    pid: int
    """The pid the holder wrote, or 0 while it has not written one."""

    def describe(self) -> str:
        if self.pid:
            return f"a hub (pid {self.pid}) is starting"
        return "a hub is starting (its pid is not written yet)"
