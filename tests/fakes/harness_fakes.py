# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test harness's seams in memory (#459): no flock, git, child process or file.

`InMemoryTestRunStore` implements `TestHarnessRunStoreInterface` and keeps the file store's
rules, refusing like it to rewrite a terminal attempt. The others
implement `MachineLockInterface`, `WorkingTreeDigestInterface`,
`TestHarnessRunExecutorInterface`, `CoverageGatesInterface`, `CoverageDataKeeperInterface`,
`EnvironmentProbeInterface`, `AtomicFileInterface` and `SupervisorSpawnerInterface`."""

import asyncio
import dataclasses
import itertools
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any
from uuid import UUID

from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.env_name_patterns import EnvNamePatterns
from vibey.infrastructure.engine.models.execution_outcome import ExecutionOutcome


class InMemoryHold:
    def __init__(self, release: Callable[[], None]) -> None:
        self._release: Callable[[], None] | None = release

    @property
    def fd(self) -> int:
        return -1

    def release(self) -> None:
        release, self._release = self._release, None
        if release is not None:
            release()


class InMemoryMachineLock:
    def __init__(self) -> None:
        self._free = asyncio.Event()
        self._free.set()
        self._holder: dict[str, object] | None = None

    async def acquire(
        self, *, timeout_seconds: float, holder: Mapping[str, object]
    ) -> InMemoryHold | None:
        if self._holder is not None and timeout_seconds <= 0:
            return None
        try:
            async with asyncio.timeout(timeout_seconds if timeout_seconds > 0 else None):
                while not self._free.is_set():
                    await self._free.wait()
        except TimeoutError:
            return None
        self._free.clear()
        self._holder = dict(holder)
        return InMemoryHold(self._release)

    def holder(self) -> dict[str, object] | None:
        return None if self._holder is None else {**self._holder, "alive": True}

    def seize(self, holder: Mapping[str, object]) -> None:
        """Another process takes the lock and keeps it."""
        self._free.clear()
        self._holder = dict(holder)

    def _release(self) -> None:
        self._holder = None
        self._free.set()


class ScriptedTreeDigest:
    """Each `cwd` answers its sequence in order, the last repeating."""

    def __init__(
        self,
        digests: Mapping[str, Sequence[str]] | None = None,
        *,
        default: str = "wt1:" + "0" * 64,
    ) -> None:
        self._digests = {cwd: list(seen) for cwd, seen in (digests or {}).items()}
        self.default = default
        self.calls: list[Path] = []

    async def digest(self, cwd: Path) -> str:
        self.calls.append(cwd)
        queued = self._digests.get(str(cwd))
        if not queued:
            return self.default
        return queued.pop(0) if len(queued) > 1 else queued[0]


class InMemoryTestRunStore:
    __test__ = False

    def __init__(self, *, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._clock = clock
        # Every entry carries when it was written, which `prune` reads as a file's mtime.
        self._requests: dict[str, tuple[datetime, Any]] = {}
        self._answers: dict[UUID, tuple[datetime, Any]] = {}
        self._attempts: dict[tuple[str, int], tuple[datetime, Any]] = {}
        self._running: dict[UUID, tuple[str, int]] = {}
        self._data: dict[UUID, datetime] = {}
        self._letters: dict[UUID, tuple[datetime, Any]] = {}
        self._replies: dict[UUID, tuple[datetime, Any]] = {}
        self._malformed: list[tuple[PurePosixPath, bytes]] = []
        self._serial = itertools.count(1)

    def ensure(self) -> None:
        self.ensured = True

    def put_request(self, request: Any) -> PurePosixPath:
        path = self._path("requests", str(getattr(request, "request_id", next(self._serial))))
        self._requests[str(path)] = (self._clock(), request)
        return path

    def take_request(self, path: PurePosixPath) -> Any:
        return self._requests[str(path)][1]

    def put_answer(self, result: Any) -> None:
        self._answers[result.request_id] = (self._clock(), result)

    def answer(self, request_id: UUID) -> Any | None:
        found = self._answers.get(request_id)
        return None if found is None else found[1]

    def recent_answers(self, limit: int) -> tuple[Any, ...]:
        newest = sorted(
            self._answers.items(), key=lambda item: (item[1][0], str(item[0])), reverse=True
        )
        return tuple(result for _, (_, result) in newest[:limit])

    def begin(self, record: Any) -> Any:
        number = 1 + max((n for key, n in self._attempts if key == record.key), default=0)
        numbered = dataclasses.replace(record, attempt=number)
        self._attempts[(record.key, number)] = (self._clock(), numbered)
        self._running[record.run_id] = (record.key, number)
        return numbered

    def finish(self, record: Any) -> None:
        if record.outcome is None:
            raise ValueError("finish needs a terminal record: its outcome is None")
        place = (record.key, record.attempt)
        held = self._attempts.get(place)
        if held is not None and held[1].outcome is not None:
            raise ValueError("a terminal test-run record is never rewritten")
        self._attempts[place] = (self._clock(), record)
        self._running.pop(record.run_id, None)

    def attempts(self, key: str) -> tuple[Any, ...]:
        return tuple(record for (k, _), (_, record) in sorted(self._attempts.items()) if k == key)

    def attempts_as_recorded(self, key: str) -> tuple[Any, ...]:
        return tuple(
            record.as_attempt(answered=self.is_answered(record.run_id))
            for record in self.attempts(key)
        )

    def running(self) -> tuple[Any, ...]:
        return tuple(self._attempts[place][1] for place in self._running.values())

    def log_path(self, run_id: UUID) -> PurePosixPath:
        return self._path("logs", f"{run_id}.log")

    def supervisor_log_path(self, request_id: UUID) -> PurePosixPath:
        return self._path("logs", f"supervisor-{request_id}.log")

    def data_dir(self, run_id: UUID) -> PurePosixPath:
        self._data.setdefault(run_id, self._clock())
        return self._path("data", str(run_id))

    def dead_letter(self, letter: Any) -> None:
        self._letters.setdefault(letter.run_id, (self._clock(), letter))

    def dead_letter_by_run(self, run_id: UUID) -> Any | None:
        found = self._letters.get(run_id)
        return None if found is None else found[1]

    def dead_letter_for_request(self, request_id: UUID) -> Any | None:
        letters = self.dead_letters(include_answered=True)
        return next((letter for letter in letters if letter.request_id == request_id), None)

    def dead_letters(self, *, include_answered: bool = False) -> tuple[Any, ...]:
        kept = [
            letter
            for run_id, (_, letter) in self._letters.items()
            if include_answered or not self.is_answered(run_id)
        ]
        return tuple(sorted(kept, key=lambda d: (d.dead_lettered_at, str(d.run_id))))

    def answer_dead_letter(self, answer: Any) -> None:
        if answer.run_id in self._replies:
            raise ValueError(f"dead letter {answer.run_id} is already answered")
        self._replies[answer.run_id] = (self._clock(), answer)

    def is_answered(self, run_id: UUID) -> bool:
        return run_id in self._replies

    def put_malformed(
        self, raw: bytes, *, message_id: str | None, reason: str, received_at: datetime
    ) -> PurePosixPath:
        path = self._path("malformed", f"{next(self._serial)}.bin")
        self._malformed.append((path, raw))
        return path

    def malformed(self) -> tuple[PurePosixPath, ...]:
        return tuple(path for path, _ in self._malformed)

    def prune(self, *, older_than: datetime) -> int:
        removed = 0
        running = set(self._running)
        for place, (written, record) in list(self._attempts.items()):
            if written < older_than and record.outcome is not None:
                del self._attempts[place]
                removed += 1
        for run_id, written in list(self._data.items()):
            if written < older_than and run_id not in running:
                del self._data[run_id]
                removed += 1
        removed += self._expire(self._answers, older_than)
        removed += self._expire(self._requests, older_than)
        for run_id, (replied, _) in list(self._replies.items()):
            letter = self._letters.get(run_id)
            if replied < older_than and (letter is None or letter[0] < older_than):
                del self._replies[run_id]
                removed += 1
                if self._letters.pop(run_id, None) is not None:
                    removed += 1
        return removed

    @staticmethod
    def _expire[K](entries: dict[K, tuple[datetime, Any]], older_than: datetime) -> int:
        old = [key for key, (written, _) in entries.items() if written < older_than]
        for key in old:
            del entries[key]
        return len(old)

    @staticmethod
    def _path(folder: str, name: str) -> PurePosixPath:
        return PurePosixPath("memory://") / folder / name


@dataclasses.dataclass(frozen=True)
class ScriptedRun:
    exit_code: int = 0
    timed_out: bool = False
    output: bytes = b""
    spawn_error: str | None = None


@dataclasses.dataclass(frozen=True)
class RecordedRun:
    argv: tuple[str, ...]
    cwd: Path
    env: dict[str, str]
    bound_seconds: float
    pass_fds: tuple[int, ...]


class ScriptedTestRunExecutor:
    """Runs nothing; answers by argv, a pass with no output when unscripted."""

    __test__ = False

    def __init__(
        self,
        runs: Mapping[tuple[str, ...], ScriptedRun] | None = None,
        *,
        tail_bytes: int = 65536,
    ) -> None:
        self._runs = dict(runs or {})
        self._tail_bytes = tail_bytes
        self._logs: dict[str, bytes] = {}
        self._release: asyncio.Event | None = None
        self.calls: list[RecordedRun] = []

    def hold(self) -> None:
        """The next runs do not end until `stop`."""
        self._release = asyncio.Event()

    async def run(
        self,
        *,
        argv: tuple[str, ...],
        cwd: Path,
        env: Mapping[str, str],
        bound_seconds: float,
        log_path: PurePosixPath,
        pass_fds: tuple[int, ...] = (),
    ) -> ExecutionOutcome:
        self.calls.append(RecordedRun(argv, cwd, dict(env), bound_seconds, pass_fds))
        scripted = self._runs.get(argv, ScriptedRun())
        self._logs[str(log_path)] = scripted.output
        if self._release is not None:
            await self._release.wait()
        failed = scripted.spawn_error is not None
        return ExecutionOutcome(
            exit_code=None if failed else scripted.exit_code,
            timed_out=scripted.timed_out,
            unexecutable=failed,
            detail=f"cannot execute {argv[0]}: {scripted.spawn_error}" if failed else "",
            duration_seconds=0.0,
            output_tail=self.tail(log_path),
            load_before=None,
            load_after=None,
        )

    def tail(self, log_path: PurePosixPath) -> str:
        data = self._logs.get(str(log_path), b"")[-self._tail_bytes :]
        return data.decode("utf-8", errors="replace")

    async def stop(self) -> bool:
        release, self._release = self._release, None
        if release is None:
            return False
        release.set()
        return True


class ScriptedCoverageGates:
    """Every gate passes unless scripted by its `include`."""

    def __init__(self, passed: Mapping[str, bool] | None = None) -> None:
        self._passed = dict(passed or {})
        self.calls = 0

    async def check(
        self,
        *,
        cwd: Path,
        data_file: Path,
        gates: Sequence[CoverageGate],
        env: Mapping[str, str],
    ) -> tuple[GateReport, ...]:
        self.calls += 1
        reports = []
        for gate in gates:
            passed = self._passed.get(gate.include, True)
            reports.append(
                GateReport(gate.include, gate.fail_under, passed, 0 if passed else 2, "")
            )
        return tuple(reports)


class InMemoryCoverageDataKeeper:
    def __init__(self, *, wrote_data: bool = True) -> None:
        self._wrote_data = wrote_data
        self._kept: set[str] = set()
        self.restored: list[Path] = []

    def keep(self, *, data_file: Path, keep_dir: Path) -> Path | None:
        if not self._wrote_data:
            return None
        kept = keep_dir / "coverage"
        self._kept.add(str(Path(str(kept))))
        return kept

    def restore(self, *, kept: Path | None, cwd: Path) -> bool:
        if kept is None or str(Path(str(kept))) not in self._kept:
            return False
        self.restored.append(cwd)
        return True


class ScriptedEnvironmentProbe:
    def __init__(self, *, pass_env: tuple[str, ...] = ("VIBEY_TEST_*",)) -> None:
        self._pass_env = EnvNamePatterns(pass_env)

    def python_identity(self) -> str:
        return "memory"

    def distributions_digest(self) -> str:
        return "0" * 64

    async def database_version(self, environ: Mapping[str, str]) -> str:
        return "unset"

    async def probe(
        self, environ: Mapping[str, str]
    ) -> tuple[TestEnvironment, tuple[tuple[str, str], ...]]:
        values = tuple(sorted(self._pass_env.select(environ)))
        environment = TestEnvironment.from_values(
            python=self.python_identity(),
            distributions=self.distributions_digest(),
            database=await self.database_version(environ),
            values=values,
        )
        return environment, values


class InMemoryAtomicFile:
    def __init__(self) -> None:
        self.written: dict[Path, bytes] = {}

    def write(self, path: Path, data: bytes) -> None:
        self.written[path] = data


@dataclasses.dataclass(frozen=True)
class SpawnCall:
    argv: tuple[str, ...]
    env: dict[str, str]
    cwd: Path
    log_path: Path


class RecordingSupervisorSpawner:
    """Starts nothing. `on_spawn` stands in for the supervisor, given the request file."""

    def __init__(
        self,
        *,
        argv_prefix: tuple[str, ...] = ("supervisor",),
        on_spawn: Callable[[Path], None] | None = None,
    ) -> None:
        self._argv_prefix = argv_prefix
        self._on_spawn = on_spawn
        self._pids = itertools.count(4000)
        self.calls: list[SpawnCall] = []

    async def spawn(
        self,
        *,
        request_file: Path,
        config_path: Path | None,
        log_path: Path,
        env: Mapping[str, str],
        cwd: Path,
    ) -> int:
        argv = (*self._argv_prefix, str(request_file))
        if config_path is not None:
            argv = (*argv, "--config", str(config_path))
        self.calls.append(SpawnCall(argv, dict(env), cwd, log_path))
        if self._on_spawn is not None:
            self._on_spawn(request_file)
        return next(self._pids)
