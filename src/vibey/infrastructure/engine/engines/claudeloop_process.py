# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Bounded ClaudeLoop subprocess boundary for live DESIGN work.

Every invocation has explicit turn and dollar ceilings and disables automatic
model escalation.  The executor is injected so command construction and run
artifact parsing can be verified without launching or paying for a model run.
"""

import asyncio
import json
import os
import re
import shutil
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from vibey.application.engine.dto import RunSpec
from vibey.application.engine.worker import CapacityDeferred
from vibey.domain.engine.engine import IsolationLevel
from vibey.infrastructure.engine.container.interfaces.container_interfaces import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.engines.argv import build_argv
from vibey.infrastructure.engine.engines.descriptors import CLAUDELOOP
from vibey.infrastructure.engine.engines.engine_environment import EngineEnvironmentPolicy
from vibey.infrastructure.engine.engines.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.engines.plan_writer import plan_path, write_plan
from vibey.infrastructure.engine.engines.worktree_files import (
    ContainedFiles,
    PlainFiles,
    RefusingReads,
)
from vibey.infrastructure.engine.interfaces import CommandExecutor
from vibey.infrastructure.engine.process.interfaces import ChildEnvironmentInterface

_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class AsyncSubprocessExecutor:
    """Runs one bounded claudeloop DESIGN/DECOMPOSE session. Satisfies
    `infrastructure/interfaces.CommandExecutor`.

    The session runs model-chosen shell commands, so it starts from claudeloop's
    allow-listed environment (`EngineEnvironmentPolicy`), never the worker's copy --
    by default the defaults; the CLI passes the project's policy.
    """

    def __init__(
        self,
        environment: ChildEnvironmentInterface | None = None,
        *,
        detach_stdin: bool = False,
    ) -> None:
        # A session in a container is started with `-i`: left inheriting the worker's stdin
        # it would read the person's terminal. Detached, it reads nothing.
        self._stdin = asyncio.subprocess.DEVNULL if detach_stdin else None
        self._environment = (
            EngineEnvironmentPolicy().environment(CLAUDELOOP)
            if environment is None
            else environment
        )

    async def execute(self, argv: tuple[str, ...]) -> CommandResult:
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=self._stdin,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._environment.build(),
        )
        try:
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            process.terminate()
            await process.wait()
            raise
        return CommandResult(process.returncode or 0, stdout.decode(), stderr.decode())


# (turns, dollars) from one completed run. Async because the only real
# implementation writes to the ledger.
SpendRecorder = Callable[[int, float], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class ClaudeLoopResult:
    run_id: str
    run_dir: Path
    response: str
    # What the run actually cost. claudeloop writes a `cost_usd` on every
    # turn.completed event; before this existed the design path read
    # events.jsonl for the last assistant message and discarded the rest,
    # so DESIGN spend never reached the ledger and the budget brake --
    # which sums TurnCompleted and BudgetSpent -- computed zero for it.
    turns: int = 0
    cost_usd: float = 0.0


class ClaudeLoopProcess:
    def __init__(
        self,
        *,
        executor: CommandExecutor,
        max_turns: int,
        max_dollars: float,
        spend_recorder: SpendRecorder | None = None,
        launcher: EngineLauncherInterface | None = None,
        environment: ChildEnvironmentInterface | None = None,
    ) -> None:
        if (launcher is None) != (environment is None):
            raise ValueError(
                "a contained session needs both its launcher and the environment it passes"
            )
        if max_turns < 1 or not 0 < max_dollars <= 10:
            raise ValueError("live runs require a positive turn cap and a dollar cap at most 10")
        self._executor = executor
        self._max_turns = max_turns
        self._max_dollars = max_dollars
        # Optional so a caller with no ledger (conformance, tests) still
        # works. Wired in production, because a run whose cost nothing
        # records is a run the budget brake cannot see.
        self._spend_recorder = spend_recorder
        # At `container`/`vm` isolation DESIGN and DECOMPOSE run in the same box as BUILD: the
        # session is wrapped by the launcher, and every file the host reads back from the
        # worktree is read without following a link the session could have planted.
        self._launcher = launcher
        self._environment = environment
        self._isolation = IsolationLevel.WORKTREE if launcher is None else launcher.level

    def _files(self, worktree: Path) -> WorktreeFilesInterface:
        if self._launcher is None:
            return PlainFiles()
        return RefusingReads(ContainedFiles(worktree))

    async def _execute(self, argv: tuple[str, ...], spec: RunSpec) -> CommandResult:
        if self._launcher is None or self._environment is None:
            return await self._executor.execute(argv)
        run_id = f"design-{spec.run_id.hex[:12]}"
        wrapped = await self._launcher.wrap(
            argv, run_id=run_id, worktree=spec.worktree_path, env=self._environment.build()
        )
        # The runtime client is found on the host, never inside the image.
        try:
            return await self._executor.execute(
                (shutil.which(wrapped[0]) or wrapped[0], *wrapped[1:])
            )
        finally:
            # Ending the client does not stop its container: remove it by name (a no-op once
            # `--rm` has).
            with suppress(Exception):
                await self._launcher.kill(run_id)

    async def run(self, spec: RunSpec, *, web_search: bool = False) -> ClaudeLoopResult:
        if spec.isolation is not self._isolation:
            raise ValueError(
                f"the run asks for {spec.isolation.value!r} isolation but this process gives "
                f"{self._isolation.value!r}: refusing to run it"
            )
        files = self._files(spec.worktree_path)
        contained = self._launcher is not None
        reusable = _find_reusable_result(spec, files, contained=contained)
        if reusable is not None:
            return reusable
        if contained:
            files.write_text(plan_path(spec), spec.prompt)
        else:
            write_plan(spec)
        argv = (
            *build_argv(CLAUDELOOP, spec),
            "--max-turns",
            str(self._max_turns),
            "--max-dollars",
            format(self._max_dollars, "g"),
            "--no-auto-model",
            "--max-wait",
            "1",
            # Only a caller that asks for web search gets it (DESIGN's bounded research does):
            # the descriptor no longer gives every run `--web-search` (SP-LOOPS Phase 4, R4).
            # These sessions carry no capability snapshot, so claudeloop accepts the flag.
            *(("--web-search",) if web_search else ()),
        )
        completed = await self._execute(argv, spec)
        if completed.returncode != 0:
            capacity = _capacity_deferred(spec.worktree_path, completed.stderr, files)
            if capacity is not None:
                raise capacity
            recovered = _reported_structured_result(spec.worktree_path, completed.stderr, files)
            if recovered is not None:
                await self._record(recovered)
                return recovered
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"claudeloop failed with exit {completed.returncode}: {detail}")
        run_id = _reported_run_id(completed.stderr)
        run_dir = spec.worktree_path / CLAUDELOOP.state_dir / "runs" / run_id
        events_path = run_dir / "events.jsonl"
        turns, dollars = _run_spend(events_path, files)
        result = ClaudeLoopResult(
            run_id, run_dir, _last_response(events_path, files), turns, dollars
        )
        await self._record(result)
        return result

    async def _record(self, result: ClaudeLoopResult) -> None:
        """Report a completed run's spend, if anyone is listening.

        Not called for a reused result: `_find_reusable_result` returns a
        run that already happened, and charging its cost a second time
        would make the brake trip on money nobody spent.
        """
        if self._spend_recorder is None:
            return
        if result.turns == 0 and result.cost_usd == 0.0:
            # Not a spend event. Writing one would add rows the budget
            # brake has to scan on every claim to learn nothing.
            return
        await self._spend_recorder(result.turns, result.cost_usd)


def _reported_run_id(stderr: str) -> str:
    for line in stderr.splitlines():
        if line.startswith("Run id:"):
            run_id = line.partition(":")[2].strip()
            if _RUN_ID.fullmatch(run_id):
                return run_id
    raise RuntimeError("claudeloop did not report a run id")


def _capacity_deferred(
    worktree_path: Path, stderr: str, files: WorktreeFilesInterface
) -> CapacityDeferred | None:
    try:
        run_id = _reported_run_id(stderr)
    except RuntimeError:
        return None
    events_path = worktree_path / CLAUDELOOP.state_dir / "runs" / run_id / "events.jsonl"
    text = files.read_text(events_path)
    if text is None:
        return None
    for line in reversed(text.splitlines()):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        payload = record.get("payload")
        if not isinstance(payload, dict) or payload.get("type") != "RateLimitEvent":
            continue
        reset = payload.get("resets_at")
        if payload.get("status") != "rejected" or not isinstance(reset, int | float):
            continue
        retry_at = datetime.fromtimestamp(reset, UTC)
        limit = str(payload.get("rate_limit_type", "provider"))
        detail = f"claudeloop {limit} capacity exhausted until {retry_at.isoformat()}"
        return CapacityDeferred(retry_at, detail)
    return None


def _reported_structured_result(
    worktree_path: Path, stderr: str, files: WorktreeFilesInterface
) -> ClaudeLoopResult | None:
    try:
        run_id = _reported_run_id(stderr)
    except RuntimeError:
        return None
    run_dir = worktree_path / CLAUDELOOP.state_dir / "runs" / run_id
    response = _last_response(run_dir / "events.jsonl", files)
    if not _looks_structured(response):
        return None
    return ClaudeLoopResult(run_id, run_dir, response)


def _run_spend(events_path: Path, files: WorktreeFilesInterface) -> tuple[int, float]:
    """Turns and dollars from a run's events.jsonl.

    Deliberately reads the same file `_last_response` does: the cost was
    always there, one line away from the text the design path took. Events
    that carry no usable cost count as turns with zero dollars rather than
    failing the read -- a run whose accounting is partial must still report
    the turns it took.
    """
    text = files.read_text(events_path)
    if text is None:
        return 0, 0.0
    turns = 0
    dollars = 0.0
    for line in text.splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("event_type") != "turn.completed":
            continue
        turns += 1
        payload = record.get("payload")
        cost = payload.get("cost_usd") if isinstance(payload, dict) else None
        if isinstance(cost, int | float) and not isinstance(cost, bool):
            dollars += float(cost)
    return turns, dollars


def _last_response(events_path: Path, files: WorktreeFilesInterface) -> str:
    text = files.read_text(events_path)
    if text is None:
        return ""
    for line in reversed(text.splitlines()):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        payload = record.get("payload")
        if not isinstance(payload, dict):
            continue
        event_type = record.get("event_type")
        if event_type == "chatter.assistant" and isinstance(payload.get("text"), str):
            return str(payload["text"])
        if (
            event_type == "sdk.message"
            and payload.get("type") == "ResultMessage"
            and isinstance(payload.get("result"), str)
        ):
            return str(payload["result"])
    return ""


def _find_reusable_result(
    spec: RunSpec, files: WorktreeFilesInterface, *, contained: bool
) -> ClaudeLoopResult | None:
    runs_root = spec.worktree_path / CLAUDELOOP.state_dir / "runs"
    # `resolve()` follows links, and in a container the session can plant them: the plan path
    # in its meta.json is compared as written, and the read below follows none.
    plans_root = spec.worktree_path / ".vibey" / "plans"
    plans_root = plans_root.absolute() if contained else plans_root.resolve()
    if not runs_root.is_dir():
        return None
    for run_dir in sorted(runs_root.iterdir(), reverse=True):
        if not run_dir.is_dir() or not _RUN_ID.fullmatch(run_dir.name):
            continue
        try:
            meta_text = files.read_text(run_dir / "meta.json")
            if meta_text is None:
                continue
            meta = json.loads(meta_text)
            written = Path(str(meta["plan_path"]))
            plan = Path(os.path.abspath(written)) if contained else written.resolve()
            if not plan.is_relative_to(plans_root) or files.read_text(plan) != spec.prompt:
                continue
        except (KeyError, json.JSONDecodeError, OSError):
            continue
        events_path = run_dir / "events.jsonl"
        response = _last_response(events_path, files)
        if _looks_structured(response):
            turns, dollars = _run_spend(events_path, files)
            return ClaudeLoopResult(run_dir.name, run_dir, response, turns, dollars)
    return None


def _looks_structured(response: str) -> bool:
    stripped = response.lstrip()
    candidate = stripped
    fence = stripped.find("```json")
    if fence >= 0:
        closing_fence = stripped.find("```", fence + 7)
        if closing_fence < 0:
            return False
        candidate = stripped[fence + 7 : closing_fence].strip()
    try:
        return isinstance(json.loads(candidate), dict)
    except json.JSONDecodeError:
        return False
