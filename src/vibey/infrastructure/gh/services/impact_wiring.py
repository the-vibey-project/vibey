# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_map_support import ImpactMapSupport
from vibey.infrastructure.gh.repositories.impact_map_store import ImpactMapStore
from vibey.infrastructure.gh.services.impact_config_loader import ImpactConfigLoader
from vibey.infrastructure.gh.services.impact_planner import ImpactPlanner
from vibey.infrastructure.gh.services.impact_selector import ImpactSelector
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_wiring_interface import (
    ImpactWiringInterface,
)
from vibey.infrastructure.gh.services.repo_view import RepoView


@dataclass(frozen=True)
class ImpactWiring(ImpactWiringInterface):
    """Everything one command needs, built once from a checkout and a policy file."""

    root: Path
    config: ImpactConfig
    view: RepoView
    store: ImpactMapStore
    selector: ImpactSelector
    planner: ImpactPlanner

    @classmethod
    def at(
        cls,
        root: Path,
        *,
        config_file: Path | None = None,
        runner: CommandRunnerInterface | None = None,
    ) -> ImpactWiring:
        """Raises `ValueError` when the policy file is malformed."""
        config = ImpactConfigLoader.load(config_file or root / ImpactMapSupport.CONFIG_FILE)
        view = RepoView(root, runner=runner)
        store = ImpactMapStore(view=view, config=config)
        selector = ImpactSelector(config, view)
        planner = ImpactPlanner(root=root, config=config, view=view, store=store, selector=selector)
        return cls(root, config, view, store, selector, planner)

    @staticmethod
    def tail(done: CommandResult) -> str:
        """The end of a command's output: enough to see why it stopped, never a flood."""
        from vibey.infrastructure.gh.services.impact_command import ImpactCommand

        return "\n".join(done.output.splitlines()[-ImpactCommand._OUTPUT_TAIL :])
