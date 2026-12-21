# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_save_point_store_interface import (
    NullSavePointStoreInterface,
)


class _NullSavePointStore(NullSavePointStoreInterface):
    def create(
        self,
        *,
        run_id: str,
        label: str,
        message: str = "",
        attempt: int | None = None,
        verdict_name: str = "Continue",
        summary: str = "",
        remaining_work: tuple[str, ...] = (),
    ) -> None:
        del run_id, label, message, attempt, verdict_name, summary, remaining_work
        return None

    def list_points(self, run_id: str) -> list[Any]:
        del run_id
        return []

    def unwind(self, *, run_id: str, to: str, backup: bool) -> Any:
        raise RuntimeError("save points not configured")

    def changes_since(self, since_sha: str | None) -> str:
        del since_sha
        return ""
