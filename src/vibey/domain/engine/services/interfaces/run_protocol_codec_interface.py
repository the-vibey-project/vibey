# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the run-protocol codec (ADR-0046 section 3).

Mirrors `vibey/domain/run_codec.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    pass


@runtime_checkable
class RunProtocolCodecInterface(Protocol):
    """Writes and reads run-protocol messages; decoding is strict."""

    def encode(self, message: Any) -> dict[str, object]: ...

    def decode(self, raw: Mapping[str, object]) -> Any: ...

    def to_bytes(self, message: Any) -> bytes: ...

    def from_bytes(self, body: bytes) -> Any: ...
