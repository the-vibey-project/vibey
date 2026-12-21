# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the job-dispatch envelope, the job queue names and the wait-tier plan.

Mirrors `vibey/domain/job_dispatch.py` (ADR-0016). Interfaces declare; they never consume.
The domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class JobDispatchCodecInterface(Protocol):
    def encode(self, dispatch: Any) -> dict[str, object]:
        """The dispatch as a JSON object with exactly the schema's keys."""
        ...

    def decode(self, raw: Mapping[str, object]) -> Any:
        """The dispatch an object describes; raises MalformedDispatch for anything else."""
        ...

    def to_bytes(self, dispatch: Any) -> bytes:
        """The dispatch as UTF-8 JSON with sorted keys."""
        ...

    def from_bytes(self, data: bytes) -> Any:
        """The dispatch a message body describes; raises MalformedDispatch for anything else."""
        ...
