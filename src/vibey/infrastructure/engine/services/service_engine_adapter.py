# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Service-mode engine adapter (ADR-0046 §3): the run is submitted to a loop, and its evidence
is read from the shared worktrees volume, where a subprocess adapter would have written it.

A run that needs more than a worktree names a profile the loop service declares (ADR-0139)."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator, Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.contracts.snapshot_ref import SnapshotRef
from vibey.application.engine.contracts.stop_summary import StopSummary
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_profile_ref import RunProfileRef
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.loop_config_interface import LoopConfigInterface
from vibey.infrastructure.engine.models.process_error import ProcessError
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.doctor_failure_text import DoctorFailureText
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.service_engine_adapter_interface import (
    ServiceEngineAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.session_log_interface import (
    SessionLogInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.refusing_reads import RefusingReads
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate
from vibey.infrastructure.engine.services.run_dir_tailer import RunDirTailer
from vibey.infrastructure.engine.services.run_status_file import RunStatusFile
from vibey.infrastructure.engine.services.session_log import SessionLog
from vibey.infrastructure.engine.services.stop_summary_reader import StopSummaryReader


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
        probe_cwd: Path,
        events_wait_seconds: float = 10.0,
        verdict_grace_seconds: float = 5.0,
        stop_summary_wait_seconds: float = 30.0,
        isolation: IsolationLevel = IsolationLevel.WORKTREE,
        profile: RunProfileRef | None = None,
        vibey: str = "vibey",
        session_log: SessionLogInterface | None = None,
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
        self._verdict_grace_seconds = verdict_grace_seconds
        self._probe_cwd = probe_cwd
        self._stop_summary_wait_seconds = stop_summary_wait_seconds
        self._isolation = isolation
        self._profile = profile
        self._vibey = vibey
        self._session_log = session_log or SessionLog.from_environment(os.environ)
        # What reads a run directory or a vendor error needs no process: the subprocess
        # adapter's own methods serve, so the two modes cannot disagree.
        self._local = LoopProcessAdapter(descriptor=descriptor)
        self._runs: dict[UUID, asyncio.Task[RunResult]] = {}

    async def start(self, spec: RunSpec) -> RunHandle:
        if spec.isolation is not self._isolation:
            raise ValueError(
                f"the run asks for {spec.isolation.value!r} isolation but this adapter's loop "
                f"profile gives {self._isolation.value!r}: refusing to run it"
            )
        if spec.session_id is None:
            self._files(spec.worktree_path).write_text(
                spec.worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md",
                LoopProcessAdapter._render_plan(
                    self.descriptor, spec.prompt, web=spec.web, vibey=self._vibey
                ),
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
            profile=None if self._profile is None else self._profile.name,
            profile_digest=None if self._profile is None else self._profile.digest,
            web_token_file=(
                None
                if spec.web is None or spec.web.token_file is None
                else str(spec.web.token_file)
            ),
            web_reason=None if spec.web is None or spec.web.state == "hub" else spec.web.reason,
        )
        pid = await self._submit(request)
        self._session_log.started(
            engine=self.descriptor.engine_id.value,
            run_id=str(spec.run_id),
            events_path=spec.worktree_path / run_dir / "events.jsonl",
            work_item=spec.worktree_path.name,
        )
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
            files=self._files_of(handle.run_dir),
            events_wait_seconds=self._events_wait_seconds,
            verdict_grace_seconds=self._verdict_grace_seconds,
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

    def run_status(self, handle: RunHandle) -> str | None:
        """The status in the run's `meta.json`, for a person diagnosing the run."""
        return RunStatusFile(self._files_of(handle.run_dir)).read(Path(handle.run_dir))

    def release_diagnostics(self, handle: RunHandle) -> None:
        self._runs.pop(handle.run_id, None)

    async def preflight(self) -> PreflightResult:
        try:
            version_run = await self._probe(("--version",))
            doctor = await self._probe(("doctor", *self.descriptor.doctor_args))
        except EngineQueueSaturated as exc:
            return PreflightResult(installed=False, version=None, auth_ok=False, detail=str(exc))
        if version_run.status is not RunStatus.EXITED:
            return PreflightResult(
                installed=False, version=None, auth_ok=False, detail=version_run.detail
            )
        words = ((version_run.stdout or version_run.stderr) or "").split()
        auth_ok = doctor.exit_code == 0
        said = DoctorFailureText().of(doctor.stdout or doctor.stderr or doctor.detail or "")
        return PreflightResult(
            installed=True,
            version=words[-1] if words else None,
            auth_ok=auth_ok,
            detail="" if auth_ok else said,
        )

    async def _probe(self, args: tuple[str, ...]) -> RunResult:
        accept_wait = timedelta(seconds=self._config.probe_timeout_seconds)
        now = self._clock.now()
        request = RunRequest(
            run_id=uuid4(),
            loop_id=self._loop_id,
            engine_id=self._engine_id.value,
            route_id=None,
            model_pin=self._model,
            purpose=RunPurpose.PROBE,
            args=args,
            cwd=str(self._probe_cwd),
            run_dir=None,
            supersedes=None,
            deadline_seconds=self._config.doctor_probe_timeout_seconds,
            start_by=now + accept_wait,
            capture_output=True,
            requested_at=now,
            caller=self._caller,
            profile=None if self._profile is None else self._profile.name,
            profile_digest=None if self._profile is None else self._profile.digest,
        )
        return await self._client.submit_and_wait(
            request,
            accept_wait=accept_wait,
            run_wait=timedelta(seconds=self._config.doctor_probe_timeout_seconds),
        )

    async def send_prompt(self, handle: RunHandle, text: str, *, now: bool) -> None:
        command = RunControlCommand.PROMPT_NOW if now else RunControlCommand.PROMPT_AT_BREAK
        await self._control(handle, command, text)

    async def stop(self, handle: RunHandle) -> StopSummary:
        await self._control(handle, RunControlCommand.STOP, None)
        files = self._files_of(handle.run_dir)
        summary, complete = await StopSummaryReader(
            self.descriptor.done_marker,
            files=files,
            wait_seconds=self._stop_summary_wait_seconds,
        ).read(handle.run_dir)
        remaining: list[str] = []
        snapshot = await self.snapshot(handle)
        if snapshot is not None:
            data = json.loads(files.read_text(snapshot.path) or "{}")
            remaining = data.get("remaining_work", [])
        self.release_diagnostics(handle)
        return StopSummary(
            run_id=handle.run_id,
            complete=complete,
            summary=summary or f"Stopped run {handle.run_id}",
            remaining_work=tuple(remaining),
        )

    async def _control(
        self, handle: RunHandle, command: RunControlCommand, text: str | None
    ) -> None:
        await self._client.publish_control(
            self._loop_id,
            RunControl(run_id=handle.run_id, command=command, text=text, supersedes=None),
        )

    async def snapshot(self, handle: RunHandle) -> SnapshotRef | None:
        path = handle.run_dir / "snapshots" / "latest.json"
        text = self._files_of(handle.run_dir).read_text(path)
        if text is None:
            return None
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        return SnapshotRef(
            path=path,
            schema_version=data.get("schema_version", 1),
            session_id=data.get("session_id"),
        )

    def diagnostic_tail(self, handle: RunHandle) -> str:
        """What the run's output files hold, for failure attribution, as the subprocess
        adapter keeps it."""
        worktree = self._worktree_of(handle.run_dir)
        files = self._files(worktree)
        parts: list[str] = []
        for label in ("stderr", "stdout"):
            text = files.read_text(
                worktree / ".vibey" / "diagnostics" / f"{handle.run_id}.{label}",
                errors="replace",
            )
            if text and text.strip():
                parts.append(f"[{label}] {text.strip()}")
        return "\n".join(parts)[-8_000:]

    def _files(self, worktree: Path) -> WorktreeFilesInterface:
        """An isolated session can plant links in its worktree; no link is followed there."""
        if self._isolation is IsolationLevel.WORKTREE:
            return PlainFiles()
        return RefusingReads(ContainedFiles(worktree))

    def _worktree_of(self, run_dir: Path) -> Path:
        return Path(run_dir).parents[len(Path(self.descriptor.state_dir).parts) + 1]

    def _files_of(self, run_dir: Path) -> WorktreeFilesInterface:
        return self._files(self._worktree_of(run_dir))

    def classify(self, raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        return self._local.classify(raw)

    def attribute(self, exit_code: int, tail: str) -> FailureClass:
        return self._local.attribute(exit_code, tail)
