# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""LoopProcessAdapter: real subprocess runner implementing the full EngineAdapter
protocol.

This is the production adapter that supersedes ClaudeLoopProcess. It spawns real
loop processes, streams their events.jsonl with proper translation, detects
completion via descriptor.done_marker, recognizes exit code 75 (wind-down), and
classifies capacity states using the existing classify.py machinery.

Built to work with every *loop runner via its descriptor, not one class per
engine.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import math
import os
import re
import shutil
import signal
import subprocess  # nosec B404 - fixed argv, never shell=True
import tempfile
import time
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar, TextIO
from uuid import uuid4

import structlog

from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.contracts.run_web_access import RunWebAccess
from vibey.application.engine.contracts.snapshot_ref import SnapshotRef
from vibey.application.engine.contracts.stop_summary import StopSummary
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.models.process_error import ProcessError
from vibey.infrastructure.engine.services.asyncio_process_spawner import AsyncioProcessSpawner
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.classify_support import ClassifySupport
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.engine_environment_policy import EngineEnvironmentPolicy
from vibey.infrastructure.engine.services.engine_process_launcher import EngineProcessLauncher
from vibey.infrastructure.engine.services.events_tail import EventsTail
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interfaces.asyncio_process_spawner_interface import (
    AsyncioProcessSpawnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_environment_policy_interface import (
    EngineEnvironmentPolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_process_launcher_interface import (
    EngineProcessLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.events_tail_interface import (
    EventsTailInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_process_adapter_interface import (
    LoopProcessAdapterInterface,
)
from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
    OrchestratorPythonEnvInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_group_killer_interface import (
    ProcessGroupKillerInterface,
)
from vibey.infrastructure.engine.services.interfaces.process_reaper_interface import (
    ProcessReaperInterface,
)
from vibey.infrastructure.engine.services.interfaces.session_log_interface import (
    SessionLogInterface,
)
from vibey.infrastructure.engine.services.interfaces.spawned_process_interface import (
    SpawnedProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
    SyncCommandRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.loop_events import LoopEvents
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.process_group_killer import ProcessGroupKiller
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper
from vibey.infrastructure.engine.services.refusing_reads import RefusingReads
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate
from vibey.infrastructure.engine.services.session_log import SessionLog
from vibey.infrastructure.engine.services.session_web_overlay import SessionWebOverlay
from vibey.infrastructure.engine.services.sync_command_runner import SyncCommandRunner


@dataclass(slots=True, frozen=True)
class LoopProcessAdapter(LoopProcessAdapterInterface):
    """Real subprocess adapter parameterized over EngineDescriptor.

    This replaces the separate per-engine classes with one adapter that uses
    descriptor data to build argv and translate events.
    """

    logger = structlog.get_logger(__name__)

    _active_processes: ClassVar[dict[object, SpawnedProcessInterface]] = {}

    @staticmethod
    def _signal_group(
        process: SpawnedProcessInterface, signum: int, killer: ProcessGroupKillerInterface
    ) -> None:
        """Signal the process group a session leads.

        Module-level because both `stop` and the classmethod `end_active_sessions` need it
        and it holds no state (ADR-0016's last resort, stated). ProcessLookupError (ESRCH)
        means the group is already empty; PermissionError (EPERM) is macOS refusing a group
        whose only member is a zombie. Neither leaves anything to signal.
        """
        with suppress(ProcessLookupError, PermissionError):
            killer.killpg(process.pid, signum)

    _diagnostic_files: ClassVar[dict[object, tuple[TextIO, TextIO]]] = {}

    _help_text_cache: ClassVar[dict[str, str]] = {}

    _ANSI_ESCAPE = re.compile(r"\x1b(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    MODEL_VOICE_CONTRACT = (
        "Voice contract (mandatory, with no exceptions): in every response, refer to yourself "
        "only as I/me/my/mine/myself; address the operator only as you/your/yours/yourself; "
        "never call yourself the agent, assistant, model, or another third-person label. Use "
        "we/us/our/ours/ourselves only in direct speech to the operator when explicitly meaning "
        "yourself and the operator together, never for yourself alone or in self-talk. The same "
        "rule governs your hidden thinking and reasoning channel: it is model-authored "
        "self-talk, not direct speech to the operator, so it never uses we, us, our, ours, or "
        "ourselves."
    )

    @staticmethod
    def _render_plan(
        descriptor: EngineDescriptor,
        prompt: str,
        *,
        web: RunWebAccess | None = None,
        vibey: str = "vibey",
    ) -> str:
        """Render a vendor-compatible work plan without dropping prompt detail.

        With `web`, the plan says what the session's web access is: how to run `vibey search` and
        `vibey fetch` (as `vibey`) through the hub, or that search is unavailable and why
        (SP-LOOPS Phase 6). Module-level as it was: it holds no state."""
        summary = next(
            (line.strip() for line in prompt.splitlines() if line.strip()), "Complete task"
        )
        prompt = f"{LoopProcessAdapter.MODEL_VOICE_CONTRACT}\n\n{prompt}"
        note = SessionWebOverlay.session_web_overlay().plan_note(web, vibey)
        if note is not None:
            prompt = f"{prompt.rstrip()}\n\n{note}\n"
        if descriptor.engine_id is not EngineId.CODEXLOOP:
            return prompt

        return f"# Work Plan\n\n- [ ] {summary}\n\n## Instructions\n\n{prompt}\n"

    isolate_python_env = ChildEnvironment.without_python_env

    descriptor: EngineDescriptor
    version_timeout: float = 10.0
    """`<binary> --version` wall-clock budget for preflight. A killed probe reports no
    version, which conformance reads as "below the minimum"; a caller that runs the
    real binary while the machine is busy (the full suite under xdist) widens it."""
    help_timeout: float = 30.0
    """`<binary> run --help` wall-clock budget for the flags conformance check. A killed
    probe reports no help text, so every flag the descriptor names reads as absent. It was a
    hard-coded 10 seconds, which a busy host (the suite under xdist, a push hook with other
    work running) exceeds for a Python entry point's cold start; like `version_timeout`, a
    caller that runs the real binary widens it."""
    doctor_timeout: float = 120.0
    """`<binary> doctor` wall-clock budget for preflight. claudeloop's
    doctor verifies credentials over the network and takes ~60s warm --
    the old hardcoded 30s meant every real claudeloop preflight timed out
    into the env-var fallback, which cannot see CLI-credential auth."""
    env_overlay: Mapping[str, str] = field(default_factory=dict)
    """Values vibey sets for this engine's processes -- laid over the allow-listed
    environment last, after the orchestrator's Python environment is stripped, to the
    run and to its preflight alike, so the doctor probes the same backend the run will
    use. How qwenloop learns the one local endpoint (`QWENLOOP_BASE_URL` from
    `VIBEY_OLLAMA_URL`, ADR-0038); empty for every engine whose configuration lives in
    its own files. It can never carry one of vibey's own variables."""
    environment: EngineEnvironmentPolicyInterface = field(
        default_factory=EngineEnvironmentPolicy, compare=False, repr=False
    )
    """What this engine's sessions may see of the worker's environment: an allow-list,
    never a copy. The default is the system basics plus the descriptor's own declared
    variables and credential; `build_full_worker` swaps in the project's policy
    (`engine_environment` in its config record). Every spawn -- the run, the
    `--version` and `doctor` probes, the `--help` fetch -- builds through it."""
    kill_grace_seconds: float = ProcessReaper.DEFAULT_KILL_GRACE_SECONDS
    """How long a killed preflight probe (`--version`, `doctor`) may take to be
    reaped before the adapter gives up on it and logs `engine_process_not_reaped`
    (#283). The adapter is built without the project's config, so this is a
    constructor value, like `doctor_timeout`."""
    events_wait_seconds: float = 10.0
    """How long `tail` waits for a run's `events.jsonl` to appear before it gives up and
    ends the stream. It was a hard-coded 10 seconds, which made every test of the
    never-appears path wait the whole of it; a constructor value like `doctor_timeout`."""
    stop_summary_wait_seconds: float = 30.0
    """How long `stop` waits for the runner to write a non-empty `stop-summary.md` before it
    reads whatever is there. It was a hard-coded 30 seconds, which made every test of the
    never-written path wait the whole of it; a constructor value like `doctor_timeout`."""
    stop_grace_seconds: float = 2.0
    """How long `stop` waits for a runner to exit on its stop file before it ends the
    runner's whole process group (SIGTERM, then the reaper's SIGKILL). A constructor
    value, like `kill_grace_seconds`."""
    python_env: OrchestratorPythonEnvInterface = field(
        default_factory=OrchestratorPythonEnv, compare=False, repr=False
    )
    """Where vibey's own Python environment lives, stripped from every engine
    session. Shared with the gate runner, so the two apply the same guard."""
    session_log: SessionLogInterface = field(
        default_factory=lambda: SessionLog.from_environment(os.environ),
        compare=False,
        repr=False,
    )
    """Tells the wire log where each session writes its events, so `vibey llm tail` follows
    BUILD and REVIEW as it follows DESIGN. Does nothing unless the wire log is on."""
    launcher: EngineLauncherInterface | None = field(default=None, compare=False, repr=False)
    """At `container` isolation, runs each session in a container (`EngineContainerLauncher`)
    instead of on the host. None, the default, is worktree isolation: the process runs here."""
    spawner: AsyncioProcessSpawnerInterface = field(
        default_factory=AsyncioProcessSpawner, compare=False, repr=False
    )
    """What starts a process of this engine."""
    locator: ExecutableLocatorInterface = field(
        default_factory=ExecutableLocator, compare=False, repr=False
    )
    """Where a program is on this machine."""
    runner: SyncCommandRunnerInterface = field(
        default_factory=SyncCommandRunner, compare=False, repr=False
    )
    """Runs the `--help` fetch, the one command this adapter waits for synchronously."""
    killer: ProcessGroupKillerInterface = field(
        default_factory=ProcessGroupKiller, compare=False, repr=False
    )
    """Signals a session's or a probe's process group."""
    events_tail: Callable[..., EventsTailInterface] = field(
        default=EventsTail, compare=False, repr=False
    )
    """Builds what follows a run's `events.jsonl`, from the path and `opener=`."""
    _reaper: ProcessReaperInterface = field(init=False, compare=False, repr=False)

    def __post_init__(self) -> None:
        # The descriptor's passthrough and the overlay are checked against the forbidden
        # rule now, when the adapter is built -- and again whenever a project's policy is
        # applied, since `dataclasses.replace` builds a new one -- rather than on the
        # first spawn, which may be the first BUILD session hours into a run. Building
        # the ChildEnvironment validates both; it reads no environment until build().
        self.environment.environment(
            self.descriptor, overlay=self.env_overlay, python_env=self.python_env
        )
        if not math.isfinite(self.stop_grace_seconds) or self.stop_grace_seconds <= 0:
            raise ValueError("stop grace must be a finite number of seconds greater than zero")
        # Built once, here, so an invalid grace fails when the adapter is built rather
        # than on the first probe that times out.
        object.__setattr__(
            self,
            "_reaper",
            ProcessReaper(
                grace_seconds=self.kill_grace_seconds,
                event="engine_process_not_reaped",
                context={"engine": self.descriptor.engine_id.value},
                killer=self.killer,
            ),
        )

    def _with_effective_isolation(self, spec: RunSpec) -> RunSpec:
        """`spec`, if it asks for the isolation this adapter gives; a refusal if not.

        The handlers ask for the project's configured level (`ContainerIsolation.level`); this
        adapter gives its launcher's level, or `worktree` with none. A difference is a wiring
        mistake, and it is never settled by quietly picking one: a run that asked for
        `container` must not run on the host, and one that asked for the host must not be
        reported as isolated."""
        given = IsolationLevel.WORKTREE if self.launcher is None else self.launcher.level
        if spec.isolation is not given:
            raise ValueError(
                f"the run asks for {spec.isolation.value!r} isolation but this adapter gives "
                f"{given.value!r}: refusing to run it"
            )
        return spec

    def _files(self, worktree: Path) -> WorktreeFilesInterface:
        """How the host touches files a session can write. In a container the session can
        replace any of them with a symlink to a host path, so no link is followed
        (`ContainedFiles`); on the host it is the worker's own user and nothing is gained."""
        return PlainFiles() if self.launcher is None else RefusingReads(ContainedFiles(worktree))

    def _worktree_of(self, run_dir: Path) -> Path:
        return run_dir.parents[len(Path(self.descriptor.state_dir).parts) + 1]

    def _files_of(self, run_dir: Path) -> WorktreeFilesInterface:
        """`_files` for a run directory, `<worktree>/<state_dir>/runs/<run id>`."""
        if self.launcher is None:
            return PlainFiles()
        return self._files(self._worktree_of(run_dir))

    def _engine_environment(self, session: Mapping[str, str] | None = None) -> dict[str, str]:
        """The environment every process of this engine starts with: the probes and
        the session alike, built by the engine's environment policy. A session's own
        overlay (its web access) is laid over last, and only on the run itself."""
        return self._process_launcher().environment(session)

    def _process_launcher(self) -> EngineProcessLauncherInterface:
        return EngineProcessLauncher(
            self.descriptor,
            environment=self.environment,
            env_overlay=self.env_overlay,
            python_env=self.python_env,
            spawner=self.spawner,
            locator=self.locator,
        )

    async def _spawn(
        self,
        *argv: str,
        stdout: int | TextIO,
        stderr: int | TextIO,
        cwd: Path | None = None,
        start_new_session: bool = False,
        session: Mapping[str, str] | None = None,
    ) -> SpawnedProcessInterface:
        """Start a process with the engine's allow-listed environment.

        There is no way to pass another environment, and no way to inherit the
        worker's: a spawn that could would be the one that leaks it. `session` is the
        run's own overlay, checked by the same rule (`MODEL_SESSION_FORBIDDEN`).
        `start_new_session=True` makes the child lead a process group of its own, which
        `_communicate`'s kill needs to reach everything the child started.
        """
        return await self._process_launcher().spawn(
            *argv,
            stdout=stdout,
            stderr=stderr,
            cwd=cwd,
            start_new_session=start_new_session,
            session=session,
        )

    async def _communicate(
        self, process: SpawnedProcessInterface, *, timeout: float
    ) -> tuple[bytes, bytes]:
        """Collect a probe's output. On a timeout, a cancellation or any other failure,
        kill its whole group and reap it within `kill_grace_seconds`, then re-raise.

        The kill used to reach only the probe itself, and the wait after it had no
        bound. Any helper the probe had started kept its pipes open, so preflight,
        and the worker with it, waited for as long as the helper lived (#283). The
        probe now leads its own group, so the kill reaches its helpers. A helper that
        left the group is logged and left behind, not waited on."""
        communication = asyncio.create_task(process.communicate())
        try:
            return await asyncio.wait_for(communication, timeout=timeout)
        except BaseException:
            communication.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await communication
            await self._reaper.kill_and_reap(process)
            raise

    @property
    def help_text(self) -> str | None:
        """`<binary> run --help` output, for the flags conformance check to
        verify descriptor.effort_projection/isolation_flags against.

        A plain synchronous property, not async: the conformance check reads
        it via getattr(), a sync attribute access. --help never talks to a
        vendor API or touches the filesystem beyond the binary itself, so a
        short blocking subprocess call here is a fixed, small cost, not an
        open-ended one -- unlike preflight()'s doctor/--version calls, which
        do real auth/network work and stay async.
        """
        binary = self.descriptor.binary
        binary_path = self.locator.which(binary)
        if binary_path is None:
            return None
        if binary_path in LoopProcessAdapter._help_text_cache:
            return LoopProcessAdapter._help_text_cache[binary_path]
        try:
            # A wide COLUMNS keeps Rich-based CLIs (typer/click) from
            # truncating flag names/descriptions when stdout isn't a real
            # terminal -- confirmed directly: piped without this, longer
            # flags like --append-system-prompt get cut to
            # "--append-system-pro…", which would make a real, present flag
            # look missing to a substring check.
            # Probe the same environment that start() gives the engine. In
            # particular, an inherited VIRTUAL_ENV/PYTHONPATH can make an
            # editable install resolve a different CLI than the absolute
            # entrypoint we launch, so the help contract can disagree with
            # the process that will actually run.
            env = self._engine_environment()
            env.update({"COLUMNS": "250", "LINES": "50", "NO_COLOR": "1"})
            result = self.runner.run(
                (binary_path, "run", "--help"), timeout=self.help_timeout, env=env
            )
            text = (result.stdout or "") + (result.stderr or "")
        except (OSError, subprocess.TimeoutExpired) as e:
            LoopProcessAdapter.logger.warning(
                "help_text_fetch_failed",
                engine=self.descriptor.engine_id.value,
                error=str(e),
            )
            return None
        normalized = LoopProcessAdapter._ANSI_ESCAPE.sub("", text)
        LoopProcessAdapter._help_text_cache[binary_path] = normalized
        return normalized

    @property
    def _probes_in_container(self) -> bool:
        """Whether `--version` and `doctor` run in the image the sessions will run in. A VM
        launcher is left out: it needs a linked git worktree, which a probe has no use for."""
        return self.launcher is not None and self.launcher.level is IsolationLevel.CONTAINER

    async def _probe(
        self, binary_path: str, *args: str, timeout: float
    ) -> tuple[int | None, bytes, bytes]:
        """Run `<binary> <args>` and return its exit code and output, where the sessions run.

        On the host that is the engine's binary as the worker's user. With a container
        launcher it is the image's own binary, in a container with an empty scratch directory
        as its worktree: a probe that ran the host's binary would say nothing about the one
        that will run the session (and would find none at all on a host that has not got it)."""
        if not self._probes_in_container or self.launcher is None:
            proc = await self._spawn(
                binary_path,
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
            stdout, stderr = await self._communicate(proc, timeout=timeout)
            return proc.returncode, stdout, stderr
        run_id = f"preflight-{uuid4().hex[:12]}"
        scratch = Path(tempfile.mkdtemp(prefix="vibey-preflight-"))
        try:
            wrapped = await self.launcher.wrap(
                [self.descriptor.binary, *args],
                run_id=run_id,
                worktree=scratch,
                env=self._engine_environment(),
            )
            proc = await self._spawn(
                self.locator.which(wrapped[0]) or wrapped[0],
                *wrapped[1:],
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=scratch,
                start_new_session=True,
            )
            stdout, stderr = await self._communicate(proc, timeout=timeout)
            return proc.returncode, stdout, stderr
        finally:
            with contextlib.suppress(Exception):
                await self.launcher.kill(run_id)
            shutil.rmtree(scratch, ignore_errors=True)

    async def preflight(self) -> PreflightResult:
        """Check if binary exists and auth is OK (via `doctor`)."""
        binary_path = self.locator.which(self.descriptor.binary)
        if self._probes_in_container:
            # The binary is in the image, not on this host.
            binary_path = binary_path or self.descriptor.binary
        if not binary_path:
            return PreflightResult(
                installed=False,
                version=None,
                auth_ok=False,
                detail=f"{self.descriptor.binary} not found on PATH",
            )

        # Try to get version
        try:
            _, stdout, stderr = await self._probe(
                binary_path, "--version", timeout=self.version_timeout
            )
            version_output = (stdout or stderr).decode().strip()
            version = version_output.split()[-1] if version_output else None
        except (TimeoutError, Exception) as e:
            LoopProcessAdapter.logger.warning(
                "version_check_failed",
                engine=self.descriptor.engine_id.value,
                error=str(e),
            )
            version = None

        # Check auth via doctor (if the command exists)
        auth_ok = False
        detail = ""
        try:
            returncode, stdout, stderr = await self._probe(
                binary_path, "doctor", *self.descriptor.doctor_args, timeout=self.doctor_timeout
            )
            auth_ok = returncode == 0
            if not auth_ok:
                detail = (stderr or stdout).decode().strip()[:500]
        except (TimeoutError, Exception) as e:
            LoopProcessAdapter.logger.warning(
                "doctor_check_failed",
                engine=self.descriptor.engine_id.value,
                error=str(e),
            )
            # No doctor command or it failed - check the same environment the
            # probe received as a fallback.
            auth_ok = any(self._engine_environment().get(var) for var in self.descriptor.auth_env)
            if not auth_ok:
                detail = f"No {self.descriptor.auth_env} found in environment"

        return PreflightResult(
            installed=True,
            version=version,
            auth_ok=auth_ok,
            detail=detail,
        )

    async def start(self, spec: RunSpec) -> RunHandle:
        """Build argv, write plan, spawn process, return handle."""
        spec = self._with_effective_isolation(spec)
        run_dir = spec.worktree_path / self.descriptor.state_dir / "runs" / str(spec.run_id)
        # Don't create run_dir here - let the engine create it (an engine may
        # create it with exist_ok=False and fail if it already exists)

        # Write the plan file if this is a new run
        if spec.session_id is None:
            plan_path = spec.worktree_path / ".vibey" / "plans" / f"{spec.run_id}.md"
            self._files(spec.worktree_path).write_text(
                plan_path,
                LoopProcessAdapter._render_plan(
                    self.descriptor,
                    spec.prompt,
                    web=spec.web,
                    vibey=self.environment.vibey_command(),
                ),
            )

        # Build argv using existing argv.py
        argv = RunArgvTemplate.build_argv(self.descriptor, spec)
        if self.launcher is not None:
            # The engine's binary is resolved inside the image, never on this host.
            argv = tuple(
                await self.launcher.wrap(
                    argv,
                    run_id=str(spec.run_id),
                    worktree=spec.worktree_path,
                    env=self._engine_environment(
                        SessionWebOverlay.session_web_overlay().environment(spec.web)
                    ),
                )
            )
        # The absorbed runner entrypoints are shipped in vibey's own venv. The
        # child must not inherit that venv on PATH (it could install into and
        # mutate the orchestrator environment), so resolve the executable
        # before applying the isolation below. An absolute path keeps the
        # bundled entrypoint runnable without reintroducing the venv into the
        # child's PATH; separately installed engines continue to work the same
        # way.
        argv = self._process_launcher().resolve(argv)

        # Spawn the process. Output goes to bounded-lifetime files rather than pipes:
        # pipes can deadlock a long-running engine when nobody drains them, while
        # DEVNULL throws away the only diagnostic that can distinguish a failed task
        # from a failed backend (PR #299).
        diagnostic_dir = spec.worktree_path / ".vibey" / "diagnostics"
        files = self._files(spec.worktree_path)
        stdout_path = diagnostic_dir / f"{spec.run_id}.stdout"
        stderr_path = diagnostic_dir / f"{spec.run_id}.stderr"
        stdout_file = files.open_write(stdout_path)
        stderr_file = files.open_write(stderr_path)
        try:
            LoopProcessAdapter.logger.debug(
                "spawning_process",
                engine=self.descriptor.engine_id.value,
                argv=" ".join(argv),
                stdout=str(stdout_path),
                stderr=str(stderr_path),
            )
            # Its own process group, so `stop` -- and a worker shutting down -- can end
            # everything the runner started, not just the runner (a background test
            # server, a shell's children). The group also means a Ctrl-C of the worker
            # no longer reaches the session, which `end_active_sessions` makes up for.
            # The run's web access (SP-LOOPS Phase 6): the hub's address and its token file's
            # path, or that it has none -- exactly these names, never a search backend or a key.
            process = await self._spawn(
                *argv,
                stdout=stdout_file,
                stderr=stderr_file,
                cwd=spec.worktree_path,
                start_new_session=True,
                session=SessionWebOverlay.session_web_overlay().environment(spec.web),
            )
        except Exception as e:
            stdout_file.close()
            stderr_file.close()
            if self.launcher is not None:
                # `wrap` already started the container or VM; nothing else would remove it
                # before the worker exits.
                with contextlib.suppress(Exception):
                    await self.launcher.kill(str(spec.run_id))
            raise ProcessError(f"Failed to spawn {self.descriptor.binary}: {e}") from e
        LoopProcessAdapter._diagnostic_files[spec.run_id] = (stdout_file, stderr_file)

        LoopProcessAdapter.logger.info(
            "engine_started",
            engine=self.descriptor.engine_id.value,
            run_id=str(spec.run_id),
            pid=process.pid,
            argv=" ".join(argv),
        )

        # Store the process object globally to prevent garbage collection
        # (which would close stdin and kill the child process)
        LoopProcessAdapter._active_processes[spec.run_id] = process
        LoopProcessAdapter.logger.debug(
            "process_stored",
            run_id=str(spec.run_id),
            pid=process.pid,
            active_count=len(LoopProcessAdapter._active_processes),
        )

        self.session_log.started(
            engine=self.descriptor.engine_id.value,
            run_id=str(spec.run_id),
            events_path=run_dir / "events.jsonl",
            work_item=spec.worktree_path.name,
        )

        return RunHandle(
            run_id=spec.run_id,
            engine_id=self.descriptor.engine_id,
            run_dir=run_dir,
            pid=process.pid,
        )

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        """Stream events.jsonl with real-time translation.

        Reads events.jsonl line by line, translates event_type -> kind using
        loop_events.LOOP_EVENT_MAP, yields EngineEvent with the vibey EventKind
        as the kind field.
        """
        events_path = handle.run_dir / "events.jsonl"
        files = self._files_of(handle.run_dir)

        # Wait for events.jsonl to exist
        events_deadline = time.monotonic() + self.events_wait_seconds
        while files.size(events_path) is None and time.monotonic() < events_deadline:
            await asyncio.sleep(min(0.1, self.events_wait_seconds))
        if files.size(events_path) is None:
            LoopProcessAdapter.logger.warning(
                "events_file_missing",
                run_id=str(handle.run_id),
                path=str(events_path),
            )
            return

        tail = self.events_tail(events_path, opener=lambda: files.open_read(events_path))
        process_exited_without_status_since: float | None = None
        while True:
            try:
                for event in self._drain(handle, await asyncio.to_thread(tail.read_new)):
                    yield event

                # Check if done via meta.json's own status field. Every loop
                # engine's RunMeta documents the same terminal vocabulary
                # (active | stopped | finished | failed) -- none of the four
                # ever write the literal "complete". Checking for that
                # non-existent value meant this loop never broke on its own
                # for any real engine and ran until the read raised (or, if
                # nothing ever raised, forever).
                meta_text = files.read_text(handle.run_dir / "meta.json")
                if meta_text is not None:
                    meta = json.loads(meta_text)
                    if meta.get("status") in ("finished", "failed", "stopped"):
                        # The engine may have appended its last line (normally the
                        # verdict) and written the terminal status after the read at
                        # the top of this poll -- the window includes the consumer's
                        # processing of every event yielded above. Read once more
                        # before flushing, or that line is never seen and the run
                        # reads as "did not report completion".
                        late = await asyncio.to_thread(tail.read_new)
                        for event in self._drain(handle, late + tail.flush()):
                            yield event
                        break

                # A well-behaved engine always writes a terminal status
                # before its process exits. A crash, an early validation
                # failure (confirmed real: codexloop exits immediately with
                # "work plan has no checkbox items" and never touches
                # meta.json's status field), or an unhandled signal means
                # nothing will ever flip that status -- without this check
                # the loop above spins forever, exactly the failure mode its
                # own comment already warned about. Give one extra poll
                # interval after first observing the exit, in case the
                # terminal status write and process exit are racing each
                # other, then give up rather than hang indefinitely.
                process = LoopProcessAdapter._active_processes.get(handle.run_id)
                if process is not None and process.returncode is not None:
                    now = asyncio.get_running_loop().time()
                    if process_exited_without_status_since is None:
                        process_exited_without_status_since = now
                    elif now - process_exited_without_status_since > 1.0:
                        LoopProcessAdapter.logger.warning(
                            "process_exited_without_terminal_status",
                            run_id=str(handle.run_id),
                            returncode=process.returncode,
                        )
                        for event in self._drain(handle, tail.flush()):
                            yield event
                        break
                else:
                    process_exited_without_status_since = None

                await asyncio.sleep(0.5)  # Poll interval
            except Exception as e:
                LoopProcessAdapter.logger.error(
                    "tail_error",
                    run_id=str(handle.run_id),
                    error=str(e),
                )
                break

    def _drain(self, handle: RunHandle, lines: list[str]) -> list[EngineEvent]:
        """Translate each line, dropping the ones that are skipped."""
        events = (self._translate_line(handle, line) for line in lines)
        return [event for event in events if event is not None]

    def _translate_line(self, handle: RunHandle, line: str) -> EngineEvent | None:
        """Translate one events.jsonl line, or None when it is skipped.

        A blank, untyped, unknown-type or unparseable line is skipped (the last
        three are logged); a complete line is never retried.
        """
        if not line.strip():
            return None
        try:
            raw = json.loads(line)
            if not isinstance(raw, dict):
                raise ValueError(f"event line is a {type(raw).__name__}, not an object")
            # claudeloop writes {"event_type": ..., "payload": {...}}.
            # codexloop passes the wrapped codex CLI's own stream
            # through nearly verbatim, where the key is "type" and
            # the fields sit at the top level with no payload
            # envelope. Accepting only event_type/kind meant every
            # codexloop event was dropped as "event_missing_type" --
            # its whole entry in LOOP_EVENT_MAP was unreachable, and
            # conformance failures downstream (no verdict, no
            # completion) were really this one parse gap.
            event_type = raw.get("event_type") or raw.get("kind") or raw.get("type")
            if not event_type:
                LoopProcessAdapter.logger.warning(
                    "event_missing_type",
                    run_id=str(handle.run_id),
                    raw=raw,
                )
                return None

            # Translate event_type to EventKind
            kind = LoopEvents.translate_event_type(self.descriptor.engine_id, event_type)
            if kind is None:
                LoopProcessAdapter.logger.info(
                    "unknown_event_type",
                    engine=self.descriptor.engine_id.value,
                    event_type=event_type,
                    detail="skipping gracefully",
                )
                return None

            # Parse timestamp
            at_str = raw.get("at") or raw.get("timestamp") or raw.get("ts")
            at = datetime.fromisoformat(at_str) if at_str else datetime.now(UTC)

            # Enrich payload for verdict events with done_marker.
            # claudeloop's own "finished" event_type covers both
            # success and failure (see application/runner.py),
            # distinguished only by payload["success"] -- require
            # it explicitly True rather than defaulting when
            # absent, since other engines' verdict payloads use a
            # different field ("complete", not "success") whose
            # true/false state this code can't read here. A
            # missing or falsy "success" must never enrich, or a
            # failed run could report a false done_marker match.
            # A flat event (codexloop's shape) is its own payload:
            # success/complete/done_marker/usage live at the top
            # level, so an empty dict here would discard exactly
            # the fields every consumer downstream reads.
            if "payload" in raw:
                payload = dict(raw.get("payload", {}))
            else:
                payload = {
                    k: v
                    for k, v in raw.items()
                    if k not in {"event_type", "kind", "type", "at", "timestamp", "ts"}
                }
            if (
                kind == EventKind.VERDICT_RENDERED
                and "done_marker" not in payload
                and payload.get("success") is True
            ):
                payload["done_marker"] = self.descriptor.done_marker
            # Normalize the completion key: claudeloop's
            # verdict payloads say {"success": bool} while every
            # vibey consumer (run_and_record, the brief builder)
            # reads {"complete": bool}. Caught live: a real
            # claudeloop run finished its item, rendered
            # success=true, and the handler still failed it as
            # "did not report completion".
            if (
                kind == EventKind.VERDICT_RENDERED
                and "complete" not in payload
                and "success" in payload
            ):
                payload["complete"] = payload.get("success") is True
            # qwenloop and gptossloop end a run with a bare
            # {"type": "completed"} or {"type": "failed"} (qwenloop
            # application/runner.py): the event's name is the verdict.
            # Without this every sovereign BUILD session read as "did
            # not report completion" -- caught by the ULTRA proof run.
            raw_type = raw.get("type")
            if (
                kind == EventKind.VERDICT_RENDERED
                and "complete" not in payload
                and raw_type in {"completed", "failed"}
            ):
                payload["complete"] = raw_type == "completed"
                if payload["complete"]:
                    payload.setdefault("done_marker", self.descriptor.done_marker)

            # Translated event
            return EngineEvent(
                kind=kind.value,  # EventKind enum value
                at=at,
                payload=payload,
            )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            LoopProcessAdapter.logger.warning(
                "event_parse_failed",
                run_id=str(handle.run_id),
                line=line[:200],
                error=str(e),
            )
            return None

    async def send_prompt(self, handle: RunHandle, text: str, *, now: bool) -> None:
        """Write prompt to inbox/ directory for mid-run prompting."""
        inbox = handle.run_dir / "inbox"

        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        command = "prompt-now" if now else "prompt-at-break"
        prompt_file = inbox / f"{ts}-{command}.json"

        self._files_of(handle.run_dir).write_text(
            prompt_file,
            json.dumps(
                {
                    "command": command,
                    "text": text,
                }
            ),
        )

        LoopProcessAdapter.logger.info(
            "prompt_sent",
            run_id=str(handle.run_id),
            now=now,
            file=str(prompt_file),
        )

    def run_exit_code(self, handle: RunHandle) -> int | None:
        """Optional capability (discovered via ``hasattr``): the spawned
        process's exit code, or None while it still runs or once ``stop``
        has released the process reference. Read it after ``tail`` drains
        and before ``stop`` -- EXIT_CODE_WIND_DOWN here is the wind-down
        handoff signal."""
        process = LoopProcessAdapter._active_processes.get(handle.run_id)
        return None if process is None else process.returncode

    def diagnostic_tail(self, handle: RunHandle) -> str:
        """Return the child output retained for failure attribution.

        The application owns the policy for classifying this text; this adapter only
        preserves it across a process that exits before writing a structured event.
        """
        parts: list[str] = []
        for label, index in (("stderr", 1), ("stdout", 0)):
            files = LoopProcessAdapter._diagnostic_files.get(handle.run_id)
            if files is None:
                continue
            file = files[index]
            # A file opened by descriptor (`ContainedFiles`) has no path for a name: it is
            # the one `start` made, under the worktree's `.vibey/diagnostics`.
            path = (
                Path(file.name)
                if isinstance(file.name, str)
                else self._worktree_of(handle.run_dir) / ".vibey" / "diagnostics"
                / f"{handle.run_id}.{label}"
            )  # fmt: skip
            text = self._files_of(handle.run_dir).read_text(path, errors="replace")
            if text and text.strip():
                parts.append(f"[{label}] {text.strip()}")
        return "\n".join(parts)[-8_000:]

    def release_diagnostics(self, handle: RunHandle) -> None:
        """Close and forget the retained child-output handles after it is consumed."""
        files = LoopProcessAdapter._diagnostic_files.pop(handle.run_id, None)
        if files is not None:
            for file in files:
                file.close()

    async def stop(self, handle: RunHandle) -> StopSummary:
        """Send stop signal and collect stop-summary.md."""
        # Write the control shape consumed by the selected runner.  The old
        # generic ``*-stop.json`` file was invisible to every real runner:
        # paid loops poll ``*.cmd.json`` and the sovereign runner polls
        # ``control/inbox/*.json``.
        if self.descriptor.engine_id in {
            EngineId.GPTOSSLOOP,
            EngineId.QWENLOOP,
        }:
            inbox = handle.run_dir / "control" / "inbox"
            suffix = ".json"
            payload = {"type": "stop"}
        elif self.descriptor.engine_id is EngineId.CODEXLOOP:
            inbox = handle.run_dir / "inbox"
            suffix = ".json"
            payload = {"kind": "stop"}
        else:
            inbox = handle.run_dir / "inbox"
            suffix = ".cmd.json"
            payload = {"type": "stop"}
        files = self._files_of(handle.run_dir)
        stop_file = inbox / (f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%f')}-stop{suffix}")
        files.write_text(stop_file, json.dumps(payload) + "\n")

        # Wait for stop-summary.md (with timeout)
        summary_path = handle.run_dir / "stop-summary.md"
        summary_deadline = time.monotonic() + self.stop_summary_wait_seconds
        while time.monotonic() < summary_deadline and (files.size(summary_path) or 0) <= 0:
            await asyncio.sleep(min(0.5, self.stop_summary_wait_seconds))

        summary = ""
        complete = False
        remaining_work: list[str] = []

        summary_text = files.read_text(summary_path)
        if summary_text is not None:
            summary = summary_text
            # Look for done marker in summary
            complete = self.descriptor.done_marker in summary

        # Try to get remaining work from final snapshot
        snapshot_ref = await self.snapshot(handle)
        if snapshot_ref is not None:
            try:
                snapshot_data = json.loads(files.read_text(snapshot_ref.path) or "")
                remaining_work = snapshot_data.get("remaining_work", [])
            except Exception:  # noqa: BLE001  # nosec B110
                LoopProcessAdapter.logger.debug(
                    "snapshot_remaining_work_failed", run_id=str(handle.run_id)
                )

        # Clean up the process reference
        self.release_diagnostics(handle)
        process = LoopProcessAdapter._active_processes.pop(handle.run_id, None)
        if process is not None:
            await self._end_session(process)
        if self.launcher is not None:
            await self.launcher.kill(str(handle.run_id))

        return StopSummary(
            run_id=handle.run_id,
            complete=complete,
            summary=summary or f"Stopped run {handle.run_id}",
            remaining_work=tuple(remaining_work),
        )

    async def _end_session(self, process: SpawnedProcessInterface) -> None:
        """End a stopped session and everything it started.

        The runner gets `stop_grace_seconds` to exit on its stop file. Then its whole
        group gets SIGTERM, a moment to act on it, and the reaper's SIGKILL with a
        bounded reap. This runs even when the runner exited cleanly: whatever it left
        in its group (a background server, a shell's children) is ended too. This used
        to `terminate()` the runner alone and swallow any error, so descendants -- paid
        ones included -- kept running after the job had moved on.
        """
        if process.returncode is None:
            with suppress(TimeoutError):
                await asyncio.wait_for(process.wait(), timeout=self.stop_grace_seconds)
        LoopProcessAdapter._signal_group(process, signal.SIGTERM, self.killer)
        if process.returncode is None:
            with suppress(TimeoutError):
                await asyncio.wait_for(process.wait(), timeout=self.stop_grace_seconds)
        await self._reaper.kill_and_reap(process)

    @classmethod
    async def end_active_sessions(
        cls,
        *,
        grace_seconds: float = ProcessReaper.DEFAULT_KILL_GRACE_SECONDS,
        killer: ProcessGroupKillerInterface | None = None,
    ) -> int:
        """End every session this process still has running; return how many.

        A session leads its own process group, so a Ctrl-C of the worker no longer
        reaches it. The worker calls this on its way out instead, so a session never
        outlives the worker that started it. Its job's lease expires and another
        worker picks the job up: every job is idempotent under replay.
        """
        killer = killer or ProcessGroupKiller()
        reaper = ProcessReaper(
            grace_seconds=grace_seconds, event="engine_session_not_reaped", killer=killer
        )
        loop = asyncio.get_running_loop()
        ended = 0
        # Never raises: this runs in the worker's shutdown, and housekeeping that crashed
        # it (CI 2026-10-01: a session registered under another event loop made the reap
        # await a Future attached to a different loop) turned a clean exit into exit 1.
        # Each session is ended on its own; one that cannot be is reported, not skipped
        # silently, and the rest still end.
        while LoopProcessAdapter._active_processes:
            run_id, process = LoopProcessAdapter._active_processes.popitem()
            if not isinstance(getattr(process, "pid", None), int):
                LoopProcessAdapter.logger.warning(
                    "engine_session_unreapable", run_id=str(run_id), reason="no pid"
                )
                continue
            LoopProcessAdapter._signal_group(process, signal.SIGTERM, killer)
            if getattr(process, "_loop", loop) is not loop:
                # Another loop's process cannot be awaited here; its group is killed and
                # that loop's own child watcher reaps it.
                LoopProcessAdapter._signal_group(process, signal.SIGKILL, killer)
                ended += 1
                continue
            try:
                await reaper.kill_and_reap(process)
            except Exception as exc:  # noqa: BLE001 - reported below, never raised in shutdown
                LoopProcessAdapter.logger.warning(
                    "engine_session_end_failed",
                    run_id=str(run_id),
                    pid=process.pid,
                    error=str(exc),
                )
                continue
            ended += 1
        return ended

    async def snapshot(self, handle: RunHandle) -> SnapshotRef | None:
        """Read snapshots/latest.json."""
        snapshot_path = handle.run_dir / "snapshots" / "latest.json"
        text = self._files_of(handle.run_dir).read_text(snapshot_path)
        if text is None:
            return None

        try:
            data = json.loads(text)
            return SnapshotRef(
                path=snapshot_path,
                schema_version=data.get("schema_version", 1),
                session_id=data.get("session_id"),
            )
        except (json.JSONDecodeError, KeyError) as e:
            LoopProcessAdapter.logger.warning(
                "snapshot_parse_failed",
                run_id=str(handle.run_id),
                error=str(e),
            )
            return None

    def classify(self, raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        """Classify capacity state using existing classify.py."""
        return ClassifySupport.classify_capacity(self.descriptor.engine_id, raw)

    def attribute(self, exit_code: int, tail: str) -> FailureClass:
        """Attribute failure class using existing classify.py."""
        return ClassifySupport.attribute_failure(exit_code, tail)
