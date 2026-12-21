# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.services.interfaces.remote_workflows_settings_interface import (
    RemoteWorkflowsSettingsInterface,
)


@dataclass(frozen=True)
class RemoteWorkflowsSettings(RemoteWorkflowsSettingsInterface):
    """Where `vibey -w` sends a command, and how long it waits. Declared by
    `interfaces/gh_workflows_interface.py::RemoteWorkflowsSettingsInterface`."""

    repository: str = ""
    workflow: str = "vibey-remote.yml"
    ref: str = ""
    poll_seconds: float = 10.0
    timeout_seconds: float = 3600.0

    def repo_args(self) -> tuple[str, ...]:
        return ("--repo", self.repository) if self.repository else ()
