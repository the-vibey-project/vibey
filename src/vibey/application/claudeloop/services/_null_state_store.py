# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_state_store_interface import (
    NullStateStoreInterface,
)


class _NullStateStore(NullStateStoreInterface):
    def save(self, run_id: str, state: dict[str, Any]) -> None:
        del run_id, state

    def load(self, run_id: str) -> dict[str, Any] | None:
        del run_id
        return None
