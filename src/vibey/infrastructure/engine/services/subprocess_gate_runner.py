# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Runs build.verify's gate commands (and its `git diff`), build.integrate's
integration gates and REVIEW's automated checks as real subprocesses in a
work item's worktree. No shell=True: commands are already split into argv by
the caller, so there is no injection surface from a decomposer-produced
command string.

Three things hold for every command this runner executes (#212).

**It does not run in vibey's environment.** A gate command is decomposer-produced
argv running engine-written code, so it starts from an allow-list, never a copy of
the worker's environment: the system basics (`SYSTEM_ENVIRONMENT`) plus whatever the
project declares in `gates.env_allow` (a trailing `*` names a prefix). vibey's own
variables -- `VIBEY_PG_URL`, the queue and ledger DSN, among them -- libpq's `PG*`
and git's `GIT_*` can never be declared: GIT_DIR et al. leak in from a `git commit`
hook and override `-C`/`cwd` entirely (infrastructure/git/clean_env.py), and a gate
command can invoke git indirectly. A project's own test database is another matter:
a gate may be given one, by declaring it. By default the orchestrator's own Python
environment is stripped too, through the same `ChildEnvironment` the engine spawn
uses: left in place, a gate's bare `pip install -e .` lands inside vibey's venv and
its bare `python` or `pytest` resolves to vibey's interpreter -- the venv-isolation
leak from the greeter campaign. `gates.isolate_python_env = false` opts out, for a
project whose gates really do rely on tools installed beside vibey.

**It is bounded.** Each command gets `gates.timeout_seconds` (30 minutes by
default). One that overruns is killed and reported as a failing gate, exit 124
(coreutils `timeout`'s convention), so the repair loop sees it -- not raised,
and not waited on: an unbounded `communicate()` held the job's lease for as
long as the command hung, with the heartbeat renewing it the whole time.

**It dies with everything it started.** The command leads a session of its
own and the kill goes to the whole process group, so a test server or a
`sleep` behind `sh -c` dies with it; a survivor would hold the output pipes
open and hang the next read exactly where the timed-out one hung. The kill and
the bounded reap after it are `infrastructure/process/reaper.py`'s, the one
implementation every subprocess call site shares (#283). stdin is /dev/null, so
a command that prompts reads end-of-file instead of waiting on the worker's
stdin."""

from __future__ import annotations

import asyncio
import copy
import errno
import hashlib
import math
import os
import shlex
import shutil
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

import structlog

from vibey.application.engine.models.gate_result import GateResult
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.infrastructure.engine.services.child_environment import ChildEnvironment
from vibey.infrastructure.engine.services.environment_allow_list import EnvironmentAllowList
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
    OrchestratorPythonEnvInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_gate_runner_interface import (
    SubprocessGateRunnerInterface,
)
from vibey.infrastructure.engine.services.process_reaper import ProcessReaper


class SubprocessGateRunner(SubprocessGateRunnerInterface):
    _DEFAULT_TIMEOUT_SECONDS = 1800.0

    """Per command. Generous on purpose: a project's whole test suite is one gate
command, and a cap it can hit on a slow day turns a passing suite into a
failing gate. What matters is that there is a bound at all."""

    _EXIT_TIMED_OUT = 124

    _EXIT_COULD_NOT_START = 127

    _HOST_COMMANDS: frozenset[tuple[str, ...]] = frozenset(
        {("git", "diff", "HEAD"), ("git", "rev-parse", "HEAD")}
    )

    """vibey's own commands, never engine-written: they need the host's git and the repository's
real gitdir, which a container does not have. Exact argv, so a gate cannot pass as one."""

    def __init__(
        self,
        *,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
        kill_grace_seconds: float = ProcessReaper.DEFAULT_KILL_GRACE_SECONDS,
        isolate_python_env: bool = True,
        env_allow: Iterable[str] = (),
        launcher: EngineLauncherInterface | None = None,
        python_env: OrchestratorPythonEnvInterface | None = None,
        spawn: Callable[
            ..., Awaitable[asyncio.subprocess.Process]
        ] = asyncio.create_subprocess_exec,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._spawn = spawn
        self._launcher = launcher
        self._timeout_seconds = self._positive("timeout_seconds", timeout_seconds)
        self._kill_grace_seconds = self._positive("kill_grace_seconds", kill_grace_seconds)
        self._isolate_python_env = isolate_python_env
        self._reaper = ProcessReaper(
            grace_seconds=self._kill_grace_seconds, event="gate_process_not_reaped"
        )
        self._allow = ChildEnvironment.system_environment().extended(
            env_allow, forbidden=ChildEnvironment.gate_forbidden(), where="gates.env_allow"
        )
        self._environment = ChildEnvironment(
            self._allow,
            python_env=python_env,
            isolate_python_env=isolate_python_env,
            source=environ,
        )

    def with_launcher(self, launcher: EngineLauncherInterface) -> SubprocessGateRunner:
        """This runner, running every gate command in a container through `launcher`.

        A gate is a decomposer-written command running engine-written code (tests, builds,
        install scripts): at `container` isolation it gets the same box, network and
        environment allow-list as the session that wrote the code, not the worker's user
        account. Only vibey's own `git diff HEAD` stays on the host (`_HOST_COMMANDS`)."""
        contained = copy.copy(self)
        contained._launcher = launcher
        return contained

    def unresolved(self, programs: Sequence[str]) -> tuple[str, ...]:
        """Those of `programs` not found on the PATH a gate is given. In a container that
        PATH is the image's, which is not visible from here: nothing is reported, and the
        skip is logged."""
        if self._launcher is not None:
            structlog.get_logger(__name__).warning(
                "gate_preflight_skipped",
                reason="gates run in a container, so their PATH cannot be inspected",
                programs=list(programs),
            )
            return ()
        path = self._environment.build().get("PATH", os.defpath)
        return tuple(name for name in programs if shutil.which(name, path=path) is None)

    @classmethod
    def from_config(cls, config: Mapping[str, object]) -> SubprocessGateRunner:
        """Build a runner from the project's stored config record.

        Read off the record's `gates` object the same way `review`,
        `max_cycle_dollars` and `skills_context` are. The object is declared in
        vibey.toml's `[gates]` table (copied into the record by `vibey new`) or the
        `VibeyProject` spec's `gates`. A malformed object raises when the worker is
        built rather than silently running gates with defaults nobody asked for.
        """
        raw = config.get("gates")
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ValueError("gates project config must be an object")
        DeclaredRunner.from_config(config)  # refused here, before a project exists
        isolate = raw.get("isolate_python_env", True)
        if not isinstance(isolate, bool):
            raise ValueError("gates.isolate_python_env must be a boolean")
        env_allow = EnvironmentAllowList.parse(
            raw.get("env_allow", []),
            where="gates.env_allow",
            forbidden=ChildEnvironment.gate_forbidden(),
        )
        return cls(
            timeout_seconds=cls._seconds(
                raw, "timeout_seconds", SubprocessGateRunner._DEFAULT_TIMEOUT_SECONDS
            ),
            kill_grace_seconds=cls._seconds(
                raw, "kill_grace_seconds", ProcessReaper.DEFAULT_KILL_GRACE_SECONDS
            ),
            isolate_python_env=isolate,
            env_allow=env_allow.entries(),
        )

    @property
    def allow_list(self) -> EnvironmentAllowList:
        """Exactly what a gate command may receive of the worker's environment."""
        return self._allow

    @classmethod
    def _seconds(cls, raw: Mapping[str, object], key: str, default: float) -> float:
        value = raw.get(key, default)
        # bool is an int subclass: without this, `true` would read as a
        # one-second timeout.
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"gates.{key} must be a number of seconds")
        return cls._positive(f"gates.{key}", value)

    @staticmethod
    def _positive(name: str, value: float) -> float:
        # Zero, a negative, NaN or infinity is not a bound: each one either
        # kills every command at once or never kills anything.
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite number of seconds greater than zero")
        return float(value)

    @staticmethod
    def _service_scope(cwd: Path) -> str:
        """A name for the checkout `cwd` is in, safe as a database or container name."""
        root = next((f for f in (cwd, *cwd.parents) if (f / ".git").exists()), cwd)
        return f"v{hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:12]}"

    async def _remove_container(self, run_id: str, contained: bool) -> None:
        """Killing the runtime client does not stop its container: remove it by name."""
        if contained and self._launcher is not None:
            with suppress(Exception):
                await self._launcher.kill(run_id)

    async def _discard(
        self, child: asyncio.Future[asyncio.subprocess.Process], run_id: str, contained: bool
    ) -> None:
        """Kill the gate and remove its container, however many cancels arrive meanwhile.

        The cleanup is waited for, not abandoned, and the cancel is raised once it is done."""
        cleanup = asyncio.ensure_future(self._dispose(child, run_id, contained))
        cancelled: asyncio.CancelledError | None = None
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError as exc:
                cancelled = exc
        if cancelled is not None:
            raise cancelled

    async def _dispose(
        self, child: asyncio.Future[asyncio.subprocess.Process], run_id: str, contained: bool
    ) -> None:
        try:
            with suppress(OSError):  # a spawn that failed left nothing to kill
                await self._reaper.kill_and_reap(await child)
        finally:
            await self._remove_container(run_id, contained)

    async def run(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
        run_id = f"gate-{uuid4().hex[:12]}"
        env = {**self._environment.build(), "VIBEY_SERVICE_SCOPE": self._service_scope(cwd)}
        launcher = None if argv in SubprocessGateRunner._HOST_COMMANDS else self._launcher
        contained = launcher is not None
        program = argv[0]
        try:
            if launcher is not None:
                wrapped = await launcher.wrap(argv, run_id=run_id, worktree=cwd, env=env)
                # The runtime client is found on the host, never inside the image.
                argv_to_run: tuple[str, ...] = (
                    shutil.which(wrapped[0]) or wrapped[0],
                    *wrapped[1:],
                )
            else:
                argv_to_run = argv
            program = argv_to_run[0]
            spawning = asyncio.ensure_future(
                self._spawn(
                    *argv_to_run,
                    cwd=str(cwd),
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                    start_new_session=True,
                )
            )
            try:
                # Shielded: a cancel must not abandon a child that may already be running.
                process = await asyncio.shield(spawning)
            except asyncio.CancelledError:
                await self._discard(spawning, run_id, contained)
                raise
        except OSError as exc:
            missing = (FileNotFoundError, NotADirectoryError, PermissionError)
            if not isinstance(exc, missing) and exc.errno != errno.ENOEXEC:
                raise
            # The command never started, so nothing was tested: not an exception to
            # retry into a dead job, and not a failing test either. `started=False`
            # lets the caller say whose it is to fix; 127 is the shell's
            # command-not-found convention.
            reason = str(exc)
            if not cwd.is_dir():
                # The same error as a missing program, and a different thing to fix.
                reason, program = f"{cwd} is not a directory", ""
            return GateResult(
                SubprocessGateRunner._EXIT_COULD_NOT_START,
                "",
                f"gate command could not start: {reason}",
                started=False,
                program=program,
            )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self._timeout_seconds
            )
        except TimeoutError:
            await self._discard(spawning, run_id, contained)
            return GateResult(
                SubprocessGateRunner._EXIT_TIMED_OUT,
                "",
                f"gate command timed out after {self._timeout_seconds:g}s and was killed: "
                f"{shlex.join(argv)}",
            )
        except BaseException:
            # Cancelled (Ctrl-C on the worker, event-loop shutdown, any caller
            # that cancels the handler) or anything else: a gate never outlives
            # the task that ran it.
            await self._discard(spawning, run_id, contained)
            raise
        out, err = stdout.decode(errors="replace"), stderr.decode(errors="replace")
        log = ""
        if process.returncode and argv not in SubprocessGateRunner._HOST_COMMANDS:
            log = self._keep(argv, cwd, f"$ {shlex.join(argv)}\n{out}\n[stderr]\n{err}")
        return GateResult(process.returncode or 0, out, err, log_path=log)

    @staticmethod
    def _keep(argv: tuple[str, ...], cwd: Path, text: str) -> str:
        """Write a failed gate's whole output under the repository's common git directory:
        outside every work tree, and kept after the worktree is removed. One file per
        command and directory, so the path does not differ between identical failures.
        Returns nothing where there is no git directory or it cannot be written."""
        with suppress(OSError):
            for folder in (cwd, *cwd.parents):
                git = folder / ".git"
                if not git.exists():
                    continue
                if git.is_file():
                    pointer = git.read_text(encoding="utf-8").strip()
                    if not pointer.startswith("gitdir: "):
                        return ""
                    git = (folder / pointer.removeprefix("gitdir: ")).resolve()
                    if (git / "commondir").is_file():
                        git = (
                            git / (git / "commondir").read_text(encoding="utf-8").strip()
                        ).resolve()
                name = hashlib.sha256(f"{cwd}\0{shlex.join(argv)}".encode()).hexdigest()[:16]
                log = git / "vibey" / "gate-logs" / f"{name}.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                log.write_text(text, encoding="utf-8")
                return str(log)
        return ""
