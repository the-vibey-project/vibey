# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The check a direct build will prove its work with."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CheckChoice:
    commands: tuple[str, ...]
    source: str
    """`flag`, `gates`, `detected` or `written`."""
    notes: tuple[str, ...] = ()
    """What the building session is told besides the task."""
    files: tuple[str, ...] = ()
    """Files the work must create for the check to run."""
