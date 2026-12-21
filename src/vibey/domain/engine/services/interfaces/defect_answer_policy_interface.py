# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class DefectAnswerPolicyInterface(Protocol):
    """What an answer to a `defect` gate does to its job."""

    def abandons(self, gate_kind: str, answer: Mapping[str, object] | None) -> bool:
        """True when the answer cancels the job instead of running it again."""
        ...
