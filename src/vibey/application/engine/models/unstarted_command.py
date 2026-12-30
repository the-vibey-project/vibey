# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UnstartedCommand:
    """One gate command that never started, or that the preflight knows cannot."""

    subject: str
    command: str
    program: str
    directory: str
    reason: str
