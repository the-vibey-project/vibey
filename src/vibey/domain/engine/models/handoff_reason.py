# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The handoff envelope: the record that a conversation moved from one
engine to another, carrying proof it was verified (handoff-protocol.md)."""

from enum import StrEnum


class HandoffReason(StrEnum):
    ROTATION = "rotation"
    CAPACITY = "capacity"
    ESCALATION = "escalation"
    FAILURE = "failure"
    PHASE_TRANSITION = "phase_transition"
    OPERATOR = "operator"
