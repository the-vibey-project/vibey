# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The pinned-command path through a loop (ADR-0046 §3): the port the local executor
implements, so DESIGN and DECOMPOSE cannot tell which mode they run in."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_command_executor_interface import (
    LoopCommandExecutorInterface,
)


class LoopCommandExecutor(LoopCommandExecutorInterface):
    """Sends one pinned command to a loop and waits for its captured output. A saturated
    loop raises `EngineQueueSaturated`, never caught here."""

    #: Reported for a run that ended without an exit code of its own.
    FAILED_RETURNCODE = 1

    def __init__(
        self,
        *,
        loop_id: Loop,
        engine_id: str,
        binary: str,
        client: LoopClientInterface,
        config: LoopConfigInterface,
        clock: ClockInterface,
        caller: str,
        cwd: str,
        profile: RunProfileRef | None = None,
        run_ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._loop_id = loop_id
        self._engine_id = engine_id
        self._binary = binary
        self._client = client
        self._config = config
        self._clock = clock
        self._caller = caller
        self._cwd = cwd
        self._profile = profile
        self._run_ids = run_ids

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        # The seat puts its own binary in front of `args`, so argv[0] is not sent. It must
        # still name this adapter: dropping anything else would run a different program.
        if not argv or Path(argv[0]).name != self._binary:
            raise ValueError(
                f"a pinned command for {self._engine_id} must start with {self._binary}, "
                f"not {argv[0] if argv else 'nothing'}"
            )
        now = self._clock.now()
        accept_wait = timedelta(seconds=self._config.run_queue_wait_seconds)
        request = RunRequest(
            run_id=self._run_ids(),
            loop_id=self._loop_id,
            engine_id=self._engine_id,
            route_id=None,
            model_pin=None,
            purpose=RunPurpose.RUN,
            args=argv[1:],
            cwd=self._cwd,
            run_dir=None,
            supersedes=None,
            deadline_seconds=self._config.run_deadline_seconds,
            start_by=now + accept_wait,
            capture_output=True,
            requested_at=now,
            caller=self._caller,
            profile=None if self._profile is None else self._profile.name,
            profile_digest=None if self._profile is None else self._profile.digest,
        )
        result = await self._client.submit_and_wait(
            request,
            accept_wait=accept_wait,
            run_wait=timedelta(seconds=self._config.run_deadline_seconds),
        )
        return self._translated(result)

    def _translated(self, result: RunResult) -> CommandResult:
        stdout = result.stdout or ""
        stderr = result.stderr or ""
        if result.status is RunStatus.EXITED and result.exit_code is not None:
            return CommandResult(result.exit_code, stdout, stderr)
        reason = f"the {self._loop_id.value} run ended {result.status.value}: {result.detail}"
        return CommandResult(
            self.FAILED_RETURNCODE, stdout, f"{stderr}\n{reason}" if stderr else reason
        )
