# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the bounded claudeloop process that runs a project's DESIGN and DECOMPOSE sessions.

One place for what `vibey design`, `vibey work` and the worker all do: start from claudeloop's
allow-listed environment (the project's policy, no web grant), and, when the project's
`[isolation] level` is `container`, run the session in the same container as BUILD's (a `vm`
project's DESIGN and DECOMPOSE stay on the host).
"""

from collections.abc import Callable, Mapping

from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.services.async_subprocess_executor import AsyncSubprocessExecutor
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
from vibey.infrastructure.engine.services.container_isolation import ContainerIsolation
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.interfaces.claude_loop_process_factory_interface import (
    ClaudeLoopProcessFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.session_web_overlay import SessionWebOverlay


class ClaudeLoopProcessFactory(ClaudeLoopProcessFactoryInterface):
    """Declared by `interfaces/claudeloop_process_factory_interface.py`."""

    def __init__(self, executor: Callable[..., CommandExecutorInterface] | None = None) -> None:
        self._executor = executor

    def build(
        self,
        project_config: Mapping[str, object],
        *,
        max_turns: int,
        max_dollars: float,
        spend_recorder: ClaudeloopProcess.SpendRecorder | None,
    ) -> tuple[ClaudeLoopProcess, IsolationLevel]:
        # Given no web grant, the session is told so (`none:not-given`), as the worker's own
        # DESIGN session is: its `vibey search` then refuses rather than search as a person's.
        environment = (
            EngineEnvironmentPolicy.from_config(project_config)
            .with_overlay(SessionWebOverlay.session_web_overlay().environment(None))
            .environment(ClaudeloopLocalDescriptors.CLAUDELOOP)
        )
        isolation = ContainerIsolation.from_config(project_config)
        # Only `container`. A `vm` launcher needs a linked git worktree (it seals the gitlink
        # file), and these sessions run in the person's own checkout, whose `.git` is a
        # directory: they stay on the host at `vm`, and the docs say so.
        launcher = isolation.launcher if isolation.level is IsolationLevel.CONTAINER else None
        process = ClaudeLoopProcess(
            executor=(self._executor or AsyncSubprocessExecutor)(
                environment, detach_stdin=launcher is not None
            ),
            max_turns=max_turns,
            max_dollars=max_dollars,
            spend_recorder=spend_recorder,
            launcher=launcher,
            environment=None if launcher is None else environment,
        )
        return process, IsolationLevel.WORKTREE if launcher is None else launcher.level
