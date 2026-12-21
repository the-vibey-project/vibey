# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True)
class RemoteReport:
    """What the runner handed back: the command's exit code and what it printed."""

    exit_code: int
    stdout: str
    stderr: str
