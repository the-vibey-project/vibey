# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for labelling a machine-restored body (#1575)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RestoredBodyInterface(Protocol):
    def compose(
        self,
        forge: str,
        repository: str,
        record: Mapping[str, Any],
        *,
        field: str = "body",
        note: str = "",
    ) -> str:
        """The record's body under a header saying it was restored, from where, and by whom."""
        ...

    def marker(self, forge: str, repository: str, record: Mapping[str, Any]) -> str:
        """The hidden line that names the source object."""
        ...

    def marked(self, body: str) -> str:
        """The marker line `body` carries, or an empty string."""
        ...

    def original(self, body: str) -> str:
        """`body` without the restore header."""
        ...
