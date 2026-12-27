# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Service-mode engine adapter (ADR-0046 §3): the run is submitted to a loop, and its evidence
is read from the shared worktrees volume, where a subprocess adapter would have written it."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.infrastructure.engine.models.process_error import ProcessError
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.service_engine_adapter_interface import (
    ServiceEngineAdapterInterface,
)
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate
from vibey.infrastructure.engine.services.run_dir_tailer import RunDirTailer


class ServiceEngineAdapter(ServiceEngineAdapterInterface):
    """One engine of one loop. It holds no run state but the pending result of each run."""

    #: The exit code reported for a run that ended without one, so a tail ends.
    NO_EXIT_CODE = 1

    def __init__(
        self,
        *,
        descriptor: EngineDescriptor,
        engine_id: EngineId,
        model: str | None,
        route_id: UUID | None,
        loop_id: Loop,
        client: LoopClientInterface,
        config: LoopConfigInterface,
        clock: ClockInterface,
        caller: str,
        events_wait_seconds: float = 10.0,
    ) -> None:
        self.descriptor = descriptor
        self._engine_id = engine_id
        self._model = model
        self._route_id = route_id
        self._loop_id = loop_id
        self._client = client
        self._config = config
        self._clock = clock
        self._caller = caller
        self._events_wait_seconds = events_wait_seconds
        self._runs: dict[UUID, asyncio.Task[RunResult]] = {}

    async def start(self, spec: RunSpec) -> RunHandle:
        if spec.isolation is not IsolationLevel.WORKTREE:
            raise ValueError(
                f"the run asks for {spec.isolation.value!r} isolation but a loop service gives "
                "'worktree': refusing to run it"
            )
        if spec.session_id is None:
            # Web access is a session environment, which a run request cannot carry, so the
            # plan says nothing about the web rather than describing access it has not got.
            PlainFiles().write_text(
                spec.worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md",
                LoopProcessAdapter._render_plan(self.descriptor, spec.prompt),
            )
        run_dir = f"{self.descriptor.state_dir}/runs/{spec.run_id}"
        now = self._clock.now()
        request = RunRequest(
            run_id=spec.run_id,
            loop_id=self._loop_id,
            engine_id=self._engine_id.value,
            route_id=self._route_id,
            model_pin=self._model,
            purpose=RunPurpose.RUN,
            # The seat host prepends the binary of `engine_id`.
            args=RunArgvTemplate.build_argv(self.descriptor, spec)[1:],
            cwd=str(spec.worktree_path),
            run_dir=run_dir,
            supersedes=(
                None
                if spec.supersede_key is None
                else RunSupersede(key=spec.supersede_key, attempt=spec.attempt)
            ),
            deadline_seconds=self._config.run_deadline_seconds,
            start_by=now + timedelta(seconds=self._config.run_queue_wait_seconds),
            capture_output=False,
            requested_at=now,
            caller=self._caller,
        )
        pid = await self._submit(request)
        return RunHandle(
            run_id=spec.run_id,
            engine_id=self.descriptor.engine_id,
            run_dir=spec.worktree_path / run_dir,
            pid=pid,
        )

    async def _submit(self, request: RunRequest) -> int | None:
        """The accepted run's pid. Raises EngineQueueSaturated when no seat took it, and
        ProcessError when the loop refused it."""
        accepted: asyncio.Future[RunAccepted] = asyncio.get_running_loop().create_future()

        def on_accepted(message: RunAccepted) -> None:
            if not accepted.done():
                accepted.set_result(message)

        task = asyncio.create_task(
            self._client.submit_and_wait(
                request,
                accept_wait=timedelta(seconds=self._config.run_queue_wait_seconds),
                run_wait=timedelta(seconds=self._config.run_deadline_seconds),
                on_accepted=on_accepted,
            )
        )
        try:
            waiting: set[asyncio.Future[Any]] = {task, accepted}
            await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:
            task.cancel()
            raise
        if accepted.done():
            self._runs[request.run_id] = task
            return accepted.result().pid
        result = task.result()
        # A replayed run is answered from the cache with no acceptance: it did run.
        if result.status is not RunStatus.EXITED:
            raise ProcessError(
                f"the {self._loop_id.value} loop did not start run {request.run_id}: "
                f"{result.status.value}: {result.detail}"
            )
        self._runs[request.run_id] = task
        return None

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        tailer = RunDirTailer(
            self.descriptor,
            files=PlainFiles(),
            events_wait_seconds=self._events_wait_seconds,
        )
        async for event in tailer.tail(
            Path(handle.run_dir),
            run_id=handle.run_id,
            exit_code=lambda: self.run_exit_code(handle),
        ):
            yield event
        # The result can trail the run's own files; the wind-down exit code is read next.
        task = self._runs.get(handle.run_id)
        if task is not None:
            await asyncio.wait({task}, timeout=self._config.supersede_grace_seconds)

    def run_exit_code(self, handle: RunHandle) -> int | None:
        task = self._runs.get(handle.run_id)
        if task is None or not task.done():
            return None
        if task.cancelled() or task.exception() is not None:
            return self.NO_EXIT_CODE
        code = task.result().exit_code
        return self.NO_EXIT_CODE if code is None else code

    def release_diagnostics(self, handle: RunHandle) -> None:
        self._runs.pop(handle.run_id, None)
