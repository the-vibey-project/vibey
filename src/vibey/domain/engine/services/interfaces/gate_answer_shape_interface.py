# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind refusing an answer a gate could only ignore."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class GateAnswerShapeInterface(Protocol):
    """Says why an answer cannot move a gate of one kind."""

    def refusal(self, kind: str, answer: Mapping[str, object]) -> str | None:
        """Why `answer` would leave a `kind` gate where it was, naming the answer that
        would not; None when the gate reads it."""
        ...
