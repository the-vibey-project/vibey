# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RecordSealerInterface(Protocol):
    def seal(
        self,
        forge_class: str,
        native_class: str,
        native_id: str,
        captured_at: str,
        payload: Mapping[str, Any],
        prev: str | None,
    ) -> dict[str, Any]:
        """The record envelope for one observation, linked to `prev` and sealed."""
        ...
