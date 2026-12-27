# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for what an engine session may see of the worker's environment.

Mirrors `vibey/infrastructure/engines/engine_environment.py` (ADR-0016). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
        ChildEnvironmentInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.environment_allow_list_interface import (
        EnvironmentAllowListInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
        OrchestratorPythonEnvInterface,
    )


@runtime_checkable
class EngineEnvironmentPolicyInterface(Protocol):
    """The engine-session allow-list: the system basics, the engine's own declared
    variables and credential, and what the project's config record adds."""

    def allow_list(self, descriptor: Any) -> EnvironmentAllowListInterface:
        """Exactly what a `descriptor` session may receive."""
        ...

    def environment(
        self,
        descriptor: Any,
        *,
        overlay: Mapping[str, str] | None = ...,
        python_env: OrchestratorPythonEnvInterface | None = ...,
        source: Mapping[str, str] | None = ...,
    ) -> ChildEnvironmentInterface:
        """The builder every spawn of a `descriptor` session goes through."""
        ...

    def vibey_command(self) -> str:
        """The `vibey` a session's plan tells it to run `search` and `fetch` with: the worker's
        own, absolute, when it gave one; the bare name otherwise."""
        ...

    def applied_to(self, adapter: EngineAdapterInterface) -> EngineAdapterInterface:
        """`adapter` running under this policy when it spawns loop processes; any other
        adapter unchanged."""
        ...
