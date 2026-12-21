# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.backend_support import BackendSupport
from vibey.domain.claudeloop.services.interfaces.backend_runtime_interface import (
    BackendRuntimeInterface,
)


@dataclass(frozen=True, slots=True)
class BackendRuntime(BackendRuntimeInterface):
    """What the agent gateway and capacity probe need from a profile, already
    resolved: the environment overlay (applied on top of the inherited process
    environment, so it wins), the CLI to launch, and the accounting rules."""

    env: tuple[tuple[str, str], ...] = ()
    cli_path: str | None = None
    pass_effort: bool = True
    cost_mode: BackendSupport.CostMode = "reported"
    local: bool = False
    # Whether the legacy done-marker substring may complete a run when no
    # structured verdict arrived (domain/completion.py).
    done_marker_fallback: bool = True

    def environment(self) -> dict[str, str]:
        return dict(self.env)
