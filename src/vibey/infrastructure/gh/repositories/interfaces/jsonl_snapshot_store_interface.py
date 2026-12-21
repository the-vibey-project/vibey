# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonlSnapshotStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.append_outcome import AppendOutcome
    from vibey.infrastructure.gh.models.chain_head import ChainHead
    from vibey.infrastructure.gh.models.forge_snapshot_interface_support import Observation


@runtime_checkable
class JsonlSnapshotStoreInterface(Protocol):
    def path(self, forge_class: str) -> Path: ...

    def manifest(self) -> Mapping[str, Any] | None: ...

    def chain(self, forge_class: str) -> ChainHead: ...

    def append(
        self,
        forge_class: str,
        native_class: str,
        captured_at: str,
        observations: Sequence[Observation],
    ) -> AppendOutcome: ...

    def write_manifest(self, manifest: Mapping[str, Any]) -> Path: ...

    def records(self, forge_class: str) -> Iterator[Mapping[str, Any]]: ...
