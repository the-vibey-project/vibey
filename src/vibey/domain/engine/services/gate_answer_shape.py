# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The answers a gate can act on, for gates that ask again after any other.

A gate is answered once, so an answer its handler cannot read is spent: the job parks
on an identical gate that says nothing about why. Such an answer is refused before it
is written. Only a gate with one accepted answer is listed: elsewhere a free-form
answer is meaningful, and refusing it would take a person's words away.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from vibey.domain.engine.services.interfaces.gate_answer_shape_interface import (
    GateAnswerShapeInterface,
)
from vibey.domain.engine.services.job import Job


class GateAnswerShape(GateAnswerShapeInterface):
    """Pure. Declared by `interfaces/gate_answer_shape_interface.py`."""

    ONLY_CHOICE: Final = MappingProxyType({Job.PLAN_REVIEW_GATE_KIND: "build"})

    def refusal(self, kind: str, answer: Mapping[str, object]) -> str | None:
        choice = GateAnswerShape.ONLY_CHOICE.get(kind)
        if choice is None or answer.get("choice") == choice:
            return None
        return (
            f"a {kind} gate is answered with --choice {choice} "
            f'({{"choice": "{choice}"}}); nothing was recorded'
        )
