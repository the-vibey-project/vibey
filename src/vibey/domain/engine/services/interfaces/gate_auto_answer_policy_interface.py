# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GateAutoAnswerPolicy` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class GateAutoAnswerPolicyInterface(Protocol):
    def answer_for(self, kind: str, options: Sequence[str] = ...) -> dict[str, object] | None:
        """The answer a gate of this kind gets, or None when it waits for a person."""
        ...
