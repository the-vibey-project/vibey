# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.defect_verdict import DefectVerdict


@runtime_checkable
class RepeatedFailurePolicyInterface(Protocol):
    """Whether a job's recent failures, newest first, were all one failure."""

    def judge(self, recent: Sequence[Any], *, threshold: int) -> DefectVerdict | None: ...
