# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ClassifySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.failure_class import FailureClass


@runtime_checkable
class ClassifySupportInterface(Protocol):
    @staticmethod
    def classify_capacity(engine_id: EngineId, raw: Mapping[str, object]) -> Any: ...

    @staticmethod
    def attribute_failure(exit_code: int, tail: str) -> FailureClass:
        """Attribution order matters: a WORK-class signal (the project's own test suite failing) must win even if the tail also contains an incidental traceback, because a failing pytest must never open the engine's circuit."""
        ...
