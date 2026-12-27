# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProcessInfo:
    """One row of the process table."""

    pid: int
    ppid: int
    uid: int
    state: str
    argv: tuple[str, ...]

    @property
    def command(self) -> str:
        return " ".join(self.argv)

    @property
    def alive(self) -> bool:
        """A zombie is already dead and only waits to be reaped by its parent."""
        return not self.state.startswith("Z")
