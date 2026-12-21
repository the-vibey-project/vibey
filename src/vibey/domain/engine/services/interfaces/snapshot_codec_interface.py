# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.exported import Exported


@runtime_checkable
class SnapshotCodecInterface(Protocol):
    """Builds snapshots from rows, and reads and writes their canonical document."""

    @property
    def specs(self) -> tuple[Any, ...]: ...

    def key(self, spec: Any, row: Any) -> str: ...

    def build(self, schema: Iterable[str], tables: Mapping[str, Iterable[Any]]) -> Any: ...

    def encode(self, snapshot: Any) -> bytes: ...

    def digest(self, snapshot: Any) -> str: ...

    def decode(self, data: bytes) -> Any: ...

    def encode_export(self, exported: Exported) -> bytes: ...

    def decode_export(self, data: bytes) -> Exported: ...
