# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_run_resources_interface import (
    NullRunResourcesInterface,
)


class _NullRunResources(NullRunResourcesInterface):
    def apply_mutate(
        self, *, action: str, kind: str, value: str, name: str | None = None
    ) -> dict[str, Any]:
        del action, kind, value, name
        return {}

    def gateway_payload(self) -> dict[str, Any]:
        return {}

    def set_permission_mode(self, mode: str) -> None:
        del mode

    def set_cwd(self, path: str) -> None:
        del path
