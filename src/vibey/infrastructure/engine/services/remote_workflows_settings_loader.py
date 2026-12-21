# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Final

from vibey.infrastructure.engine.services.interfaces.remote_workflows_settings_loader_interface import (
    RemoteWorkflowsSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.remote_workflows_settings import RemoteWorkflowsSettings


class RemoteWorkflowsSettingsLoader(RemoteWorkflowsSettingsLoaderInterface):
    """Reads `VIBEY_WORKFLOWS_*`, each with the default `RemoteWorkflowsSettings` declares.

    `VIBEY_WORKFLOWS_REPOSITORY` (OWNER/NAME; empty: the working directory's git remote),
    `VIBEY_WORKFLOWS_WORKFLOW`, `VIBEY_WORKFLOWS_REF` (empty: the repository's default
    branch), `VIBEY_WORKFLOWS_POLL_SECONDS` and `VIBEY_WORKFLOWS_TIMEOUT_SECONDS`."""

    PREFIX: Final[str] = "VIBEY_WORKFLOWS_"

    def load(self, environ: Mapping[str, str]) -> RemoteWorkflowsSettings:
        defaults = RemoteWorkflowsSettings()

        def text(name: str, default: str) -> str:
            return environ.get(self.PREFIX + name, default).strip()

        def seconds(name: str, default: float) -> float:
            raw = text(name, "")
            if not raw:
                return default
            try:
                value = float(raw)
            except ValueError:
                raise ValueError(f"{self.PREFIX}{name} must be a number of seconds") from None
            if value <= 0:
                raise ValueError(f"{self.PREFIX}{name} must be positive")
            return value

        return RemoteWorkflowsSettings(
            repository=text("REPOSITORY", defaults.repository),
            workflow=text("WORKFLOW", defaults.workflow) or defaults.workflow,
            ref=text("REF", defaults.ref),
            poll_seconds=seconds("POLL_SECONDS", defaults.poll_seconds),
            timeout_seconds=seconds("TIMEOUT_SECONDS", defaults.timeout_seconds),
        )
