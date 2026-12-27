# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DriverSignal:
    """What Claude Code's `StopFailure` hook hands its command on stdin."""

    session_id: str
    transcript_path: str
    cwd: str
    error: str
    detail: str = ""
    last_message: str = ""
