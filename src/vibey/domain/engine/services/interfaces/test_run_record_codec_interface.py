# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the test-run record codec.

Mirrors `vibey/domain/test_run_record.py` (ADR-0016). Interfaces declare; they never consume. The
domain types are imported only under TYPE_CHECKING, never at run time.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dead_letter import DeadLetter
    from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer


@runtime_checkable
class TestRunRecordCodecInterface(Protocol):
    """Writes and strictly reads test-run records, dead letters and dead-letter answers."""

    def encode(self, value: Any | DeadLetter | DeadLetterAnswer) -> dict[str, object]: ...

    def decode(self, raw: Mapping[str, object]) -> Any | DeadLetter | DeadLetterAnswer:
        """Dispatches on `schema`. Raises `MalformedTestHarnessMessage` for anything it refuses."""
        ...

    def to_bytes(self, value: Any | DeadLetter | DeadLetterAnswer) -> bytes: ...

    def from_bytes(self, data: bytes) -> Any | DeadLetter | DeadLetterAnswer: ...
