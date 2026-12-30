# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.infrastructure.engine.models.claude_loop_result import ClaudeLoopResult
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.claudeloop_process import ClaudeloopProcess
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.claude_loop_process_interface import (
    ClaudeLoopProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_launcher_interface import (
    EngineLauncherInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)
from vibey.infrastructure.engine.services.plain_files import PlainFiles
from vibey.infrastructure.engine.services.plan_writer import PlanWriter
from vibey.infrastructure.engine.services.refusing_reads import RefusingReads
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate


class ClaudeLoopProcess(ClaudeLoopProcessInterface):
    def __init__(
        self,
        *,
        executor: CommandExecutorInterface,
        max_turns: int,
        max_dollars: float,
        spend_recorder: ClaudeloopProcess.SpendRecorder | None = None,
        launcher: EngineLauncherInterface | None = None,
        environment: ChildEnvironmentInterface | None = None,
        locator: ExecutableLocatorInterface | None = None,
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
        self._locator = locator or ExecutableLocator()
        self._isolation = IsolationLevel.WORKTREE if launcher is None else launcher.level

    def _files(self, worktree: Path) -> WorktreeFilesInterface:
        if self._launcher is None:
            return PlainFiles()
        return RefusingReads(ContainedFiles(worktree))

    async def _execute(self, argv: tuple[str, ...], spec: RunSpec) -> CommandResult:
        if self._launcher is None or self._environment is None:
            # Found on vibey's own PATH, as `doctor` and BUILD find it. The session's PATH has
            # vibey's virtualenv removed, so the bare name would run whatever came next.
            return await self._executor.execute(self._resolved(argv))
        run_id = f"design-{spec.run_id.hex[:12]}"
        wrapped = await self._launcher.wrap(
            argv, run_id=run_id, worktree=spec.worktree_path, env=self._environment.build()
        )
        # The runtime client is found on the host, never inside the image.
        try:
            return await self._executor.execute(self._resolved(wrapped))
        finally:
            # Ending the client does not stop its container: remove it by name (a no-op once
            # `--rm` has).
            with suppress(Exception):
                await self._launcher.kill(run_id)

    def _resolved(self, argv: Sequence[str]) -> tuple[str, ...]:
        return (self._locator.which(argv[0]) or argv[0], *argv[1:])

    async def run(self, spec: RunSpec, *, web_search: bool = False) -> ClaudeLoopResult:
        if spec.isolation is not self._isolation:
            raise ValueError(
                f"the run asks for {spec.isolation.value!r} isolation but this process gives "
                f"{self._isolation.value!r}: refusing to run it"
            )
        files = self._files(spec.worktree_path)
        contained = self._launcher is not None
        reusable = ClaudeloopProcess._find_reusable_result(spec, files, contained=contained)
        if reusable is not None:
            return reusable
        if contained:
            files.write_text(PlanWriter.plan_path(spec), spec.prompt)
        else:
            PlanWriter.write_plan(spec)
        argv = (
            *RunArgvTemplate.build_argv(ClaudeloopLocalDescriptors.CLAUDELOOP, spec),
            "--max-turns",
            str(self._max_turns),
            "--max-dollars",
            format(self._max_dollars, "g"),
            "--no-auto-model",
            # These sessions work in the person's own checkout: a save point there would
            # commit whatever they have in progress, on their branch.
            "--no-save-points",
            "--max-wait",
            "1",
            # Only a caller that asks for web search gets it (DESIGN's bounded research does):
            # the descriptor no longer gives every run `--web-search` (SP-LOOPS Phase 4, R4).
            # These sessions carry no capability snapshot, so claudeloop accepts the flag.
            *(("--web-search",) if web_search else ()),
        )
        completed = await self._execute(argv, spec)
        if completed.returncode != 0:
            capacity = ClaudeloopProcess._capacity_deferred(
                spec.worktree_path, completed.stderr, files
            )
            if capacity is not None:
                raise capacity
            recovered = ClaudeloopProcess._reported_structured_result(
                spec.worktree_path, completed.stderr, files
            )
            if recovered is not None:
                await self._record(recovered)
                return recovered
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"claudeloop failed with exit {completed.returncode}: {detail}")
        run_id = ClaudeloopProcess._reported_run_id(completed.stderr)
        run_dir = (
            spec.worktree_path / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir / "runs" / run_id
        )
        events_path = run_dir / "events.jsonl"
        turns, dollars = ClaudeloopProcess._run_spend(events_path, files)
        result = ClaudeLoopResult(
            run_id, run_dir, ClaudeloopProcess._last_response(events_path, files), turns, dollars
        )
        await self._record(result)
        return result

    def keep_reply(self, worktree: Path, result: ClaudeLoopResult) -> Path:
        """Writes the reply as plain text beside its run's records, for the operator."""
        path = result.run_dir / "unparsed-reply.txt"
        self._files(worktree).write_text(path, result.response)
        return path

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
