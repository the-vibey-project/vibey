# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Typed notification events for human gates, phase changes, and budget thresholds."""

from enum import StrEnum


class NotificationKind(StrEnum):
    HUMAN_GATE_RAISED = "human_gate_raised"
    PHASE_TRANSITIONED = "phase_transitioned"
    BUDGET_EXCEEDED = "budget_exceeded"
    RUN_COMPLETED = "run_completed"
