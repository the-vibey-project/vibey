# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.run_request import RunRequest
    from vibey.infrastructure.engine.services.interfaces.engine_environment_policy_interface import (
        EngineEnvironmentPolicyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
        EngineLauncherInterface,
    )


@runtime_checkable
class LoopRunProfilesInterface(Protocol):
    """What a run request's profile gives the run."""

    def reason_to_reject(self, request: RunRequest) -> str | None:
        """Why the named profile cannot serve `request`, or None."""
        ...

    def environment_for(self, request: RunRequest) -> EngineEnvironmentPolicyInterface:
        """The environment policy of `request`'s profile, or the default one."""
        ...

    def launcher_for(self, request: RunRequest) -> EngineLauncherInterface | None:
        """What runs `request` in a container or VM, or None for worktree isolation."""
        ...
