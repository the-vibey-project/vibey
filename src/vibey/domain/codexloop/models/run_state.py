# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class RunState(StrEnum):
    Preflight = "Preflight"
    Running = "Running"
    Evaluating = "Evaluating"
    ThrottleBackoff = "ThrottleBackoff"
    Waiting = "Waiting"
    Probing = "Probing"
    Stopping = "Stopping"
    Complete = "Complete"
    Failed = "Failed"
    Handoff = "Handoff"
