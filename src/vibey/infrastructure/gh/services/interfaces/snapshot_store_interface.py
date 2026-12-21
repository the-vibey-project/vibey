# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.append_outcome import AppendOutcome
    from vibey.infrastructure.gh.models.chain_head import ChainHead

type Observation = tuple[str, Mapping[str, Any]]


@runtime_checkable
class SnapshotStoreInterface(Protocol):
    """Keeps the records of one repository on one forge, each class its own hash chain."""

    def manifest(self) -> Mapping[str, Any] | None:
        """The manifest the last completed capture left, or `None` when there is none.

        Refuses a manifest written for a different forge or repository: a snapshot holds
        one repository, and appending a second to its chains would corrupt both.
        """
        ...

    def chain(self, forge_class: str) -> ChainHead:
        """Where the class's chain stands, loading and checking its records the first time.

        Refuses a file holding anything but this store's own records for that class.
        """
        ...

    def append(
        self,
        forge_class: str,
        native_class: str,
        captured_at: str,
        observations: Sequence[Observation],
    ) -> AppendOutcome:
        """Append one record per observation whose payload differs from the one recorded last.

        Each record links to the one before it in the class, so the chain continues across
        captures. An observation identical to the latest record for the same native object
        is counted as unchanged and not written: a capture repeated over the same moment
        appends nothing, which is what makes a rerun safe.
        """
        ...

    def write_manifest(self, manifest: Mapping[str, Any]) -> Path:
        """Replace the manifest, whole or not at all, and return where it is."""
        ...

    def records(self, forge_class: str) -> Iterator[Mapping[str, Any]]:
        """Every record of the class in file order, each checked as the store checks it.

        Refuses the file at the first line that is not this store's own, unbroken record:
        a damaged chain is never read from.
        """
        ...
