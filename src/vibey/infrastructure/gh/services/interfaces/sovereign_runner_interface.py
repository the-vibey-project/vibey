# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.launch_agent_unit import LaunchAgentUnit
    from vibey.infrastructure.gh.models.registered_runner import RegisteredRunner
    from vibey.infrastructure.gh.models.runner_plan import RunnerPlan


@runtime_checkable
class SovereignRunnerInterface(Protocol):
    """Renders, installs, checks and removes the runner the tree declares.

    Nothing here loads or unloads a LaunchAgent unless it is asked to in so many words
    (`load=True`, `apply=True`); every other call reads or writes files only.
    """

    def render(self) -> tuple[RunnerPlan | None, str]:
        """The plan, or `(None, problem)` when the configuration cannot produce one."""
        ...

    def install(self, plan: RunnerPlan, *, load: bool) -> tuple[list[str], bool]:
        """Write every file; with `load`, replace the running agent.

        One line per act, and whether everything asked for happened: false when launchd
        refused to load the agent.
        """
        ...

    def next_steps(self, plan: RunnerPlan) -> list[str]:
        """The exact commands the operator runs after an install, in order."""
        ...

    def check(self, plan: RunnerPlan) -> list[str]:
        """Every way the host differs from the tree, the credential included; [] when none."""
        ...

    def credential_problems(self, plan: RunnerPlan) -> list[str]:
        """Why the runner's dedicated gh login is unusable by launchd, or rejected by the
        plan's host; [] only when GitHub accepts it. Never includes the token."""
        ...

    def registered_runners(self, plan: RunnerPlan) -> tuple[Sequence[RegisteredRunner], str]:
        """Every runner the forge lists for the plan's repository, read with the runner's own
        login, and `""`; or `((), problem)` when the listing could not be read. Never
        includes the token or anything the client said about it."""
        ...

    def strays(self, plan: RunnerPlan) -> tuple[LaunchAgentUnit, ...]:
        """Agents under `[runners] unit_prefix` that the tree no longer declares -- never the
        declared runner's, and never its heartbeat timer's."""
        ...

    def remove(self, units: Sequence[LaunchAgentUnit], *, apply: bool) -> list[str]:
        """Unload each unit and move its plist aside; without `apply`, only say so."""
        ...

    def uninstall(self, plan: RunnerPlan, *, apply: bool) -> list[str]:
        """Remove the declared agent and the files the install wrote; dry-run by default."""
        ...
