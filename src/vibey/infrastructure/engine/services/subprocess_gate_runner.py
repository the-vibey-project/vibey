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
stdin.

**An exclusive command runs alone.** A command that starts with an entry of `gates.exclusive`
(a suite that shares one emulator, say) holds a file lock for that entry while it runs, so lanes,
workers and projects on this machine take turns. Waiting for a turn does not count against the
command's own timeout."""

from __future__ import annotations

import asyncio
import copy
import errno
import hashlib
import math
import os
import shlex
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from pathlib import Path
from uuid import uuid4

import structlog

from vibey.application.engine.models.gate_result import GateResult
from vibey.capabilities.runners.services.sidecar_lock import SidecarLock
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

    _DEFAULT_LOG_KEEP = 200
    """How many failed gates' logs `gates.log_keep` keeps when it is not set."""

    _DEFAULT_LOG_MAX_BYTES = 5_000_000
    """The most one failed gate's log may hold when `gates.log_max_bytes` is not set."""

    _EXCLUSIVE_WAIT_TIMEOUTS = 8
    """How many command timeouts a gate waits for its turn before it gives up: a holder that
    long is stuck, not slow."""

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
        log_dir: Path | None = None,
        log_keep: int = _DEFAULT_LOG_KEEP,
        log_max_bytes: int = _DEFAULT_LOG_MAX_BYTES,
        exclusive: Sequence[str] = (),
    ) -> None:
        # Sorted, so two commands holding several entries take them in one order.
        self._exclusive = tuple(sorted({tuple(shlex.split(entry)) for entry in exclusive}))
        self._log_dir = log_dir
        self._log_keep = log_keep
        self._log_max_bytes = log_max_bytes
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
    def from_config(
        cls, config: Mapping[str, object], *, log_dir: Path | None = None
    ) -> SubprocessGateRunner:
        """Build a runner from the project's stored config record.

        Read off the record's `gates` object the same way `review`,
        `max_cycle_dollars` and `skills_context` are. The object is declared in
        vibey.toml's `[gates]` table (copied into the record by `vibey new`) or the
        `VibeyProject` spec's `gates`. A malformed object raises when the worker is
        built rather than silently running gates with defaults nobody asked for.
        """
        raw = config.get("gates")
        if raw is None:
            return cls(log_dir=log_dir)
        if not isinstance(raw, Mapping):
            raise ValueError("gates project config must be an object")
        DeclaredRunner.from_config(config)  # refused here, before a project exists
        isolate = raw.get("isolate_python_env", True)
        if not isinstance(isolate, bool):
            raise ValueError("gates.isolate_python_env must be a boolean")
        keep = cls._count(raw, "log_keep", SubprocessGateRunner._DEFAULT_LOG_KEEP)
        most = cls._count(raw, "log_max_bytes", SubprocessGateRunner._DEFAULT_LOG_MAX_BYTES)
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
            log_dir=log_dir,
            log_keep=keep,
            log_max_bytes=most,
            exclusive=cls._commands(raw, "exclusive"),
        )

    @property
    def allow_list(self) -> EnvironmentAllowList:
        """Exactly what a gate command may receive of the worker's environment."""
        return self._allow

    @staticmethod
    def _count(raw: Mapping[str, object], key: str, default: int) -> int:
        value = raw.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"gates.{key} must be a whole number, at least 1")
        return value

    @staticmethod
    def _commands(raw: Mapping[str, object], key: str) -> tuple[str, ...]:
        value = raw.get(key, [])
        if not isinstance(value, (list, tuple)) or not all(
            isinstance(entry, str) and entry.strip() for entry in value
        ):
            raise ValueError(f"gates.{key} must be a list of commands")
        for entry in value:
            try:
                shlex.split(entry)
            except ValueError as exc:
                raise ValueError(f"gates.{key} cannot be split: {exc}") from exc
        return tuple(value)

    @asynccontextmanager
    async def _turn(self, argv: tuple[str, ...]) -> AsyncIterator[None]:
        """Hold the lock of every `exclusive` entry `argv` starts with."""
        async with AsyncExitStack() as held:
            if self._log_dir is not None:
                lock = SidecarLock(
                    timeout_seconds=self._timeout_seconds
                    * SubprocessGateRunner._EXCLUSIVE_WAIT_TIMEOUTS,
                    poll_seconds=0.2,
                )
                # Beside the logs: the orchestrator's own state folder, outside every work tree.
                folder = self._log_dir.parent / "gate-locks"
                for entry in self._exclusive:
                    if argv[: len(entry)] == entry:
                        name = hashlib.sha256(shlex.join(entry).encode()).hexdigest()[:16]
                        await held.enter_async_context(lock.held_async(folder / name))
            yield

    def _capped(self, text: str) -> str:
        """`text`, or its last `log_max_bytes` under a line saying how much was cut."""
        data = text.encode("utf-8", errors="replace")
        cut = len(data) - self._log_max_bytes
        if cut <= 0:
            return text
        end = data[cut:].decode("utf-8", errors="ignore")
        return f"[{cut} bytes cut from the start; gates.log_max_bytes]\n{end}"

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
        async with self._turn(argv):
            return await self._execute(argv, cwd=cwd)

    async def _execute(self, argv: tuple[str, ...], *, cwd: Path) -> GateResult:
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

    def _keep(self, argv: tuple[str, ...], cwd: Path, text: str) -> str:
        """Write a failed gate's whole output into `log_dir`. That folder is the
        orchestrator's, never one derived from the work tree: a gate runs engine-written
        code, which can rewrite anything it finds there to aim this write elsewhere. One
        file per command and directory, so identical failures name the same path. Returns
        nothing when no folder is given, it is a link, or it cannot be written. Links
        above the folder are followed: they are the operator's own layout."""
        if self._log_dir is None:
            return ""
        name = hashlib.sha256(f"{cwd}\0{shlex.join(argv)}".encode()).hexdigest()[:16]
        log = self._log_dir / f"{name}.log"
        try:
            self._log_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self._log_dir.is_symlink():
                return ""
            log.unlink(missing_ok=True)  # removes a planted symlink, never its target
            handle = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(self._capped(text))
        except OSError:
            return ""
        self._prune(log)
        return str(log)

    def _prune(self, newest: Path) -> None:
        """Remove all but the `log_keep` newest logs, never the one just written."""
        with suppress(OSError):  # another worker may be pruning the same folder
            others = sorted(
                (log for log in newest.parent.glob("*.log") if log != newest),
                key=lambda log: log.lstat().st_mtime,
                reverse=True,
            )
            for log in others[self._log_keep - 1 :]:
                log.unlink(missing_ok=True)
