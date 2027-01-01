# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Infrastructure runner for automated security and code review checks."""

from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from uuid import UUID

from vibey.application.engine.models.automated_finding import AutomatedFinding
from vibey.application.engine.models.gate_command_unstartable import GateCommandUnstartable
from vibey.application.engine.models.gate_result import GateResult
from vibey.application.engine.models.unstarted_command import UnstartedCommand
from vibey.application.engine.services.interfaces.gate_runner_interface import GateRunnerInterface
from vibey.application.engine.services.interfaces.project_store_interface import (
    ProjectStoreInterface,
)
from vibey.domain.engine.models.ambiguity import Ambiguity
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.gate_program import GateProgram
from vibey.domain.engine.services.review import Review
from vibey.domain.engine.services.worktree import Worktree
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.git_branch_ownership import GitBranchOwnership
from vibey.infrastructure.engine.services.interfaces.clean_git_env_subprocess_executor_interface import (
    CleanGitEnvSubprocessExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.subprocess_automated_review_runner_interface import (
    SubprocessAutomatedReviewRunnerInterface,
)


class SubprocessAutomatedReviewRunner(SubprocessAutomatedReviewRunnerInterface):
    _MACHINERY_DIRS = (".vibey", ".claudeloop", ".codexloop")

    _DEFAULT_CODE_REVIEW: tuple[tuple[str, ...], ...] = (
        ("ruff", "check", ".")
        + tuple(part for name in _MACHINERY_DIRS for part in ("--exclude", name)),
    )

    _DEFAULT_SECURITY: tuple[tuple[str, ...], ...] = ()

    def __init__(
        self,
        *,
        projects: ProjectStoreInterface | object,
        gates: GateRunnerInterface,
        security_commands: Sequence[tuple[str, ...]] = _DEFAULT_SECURITY,
        code_review_commands: Sequence[tuple[str, ...]] | None = None,
        declared: DeclaredRunner | None = None,
        executor: CleanGitEnvSubprocessExecutorInterface | None = None,
    ) -> None:
        self._projects = projects
        self._gates = gates
        self._security_commands = tuple(security_commands)
        self._narrow = code_review_commands is None
        """Nothing was configured, so the default is narrowed to what was built."""
        self._code_review_commands = (
            self._DEFAULT_CODE_REVIEW
            if code_review_commands is None
            else tuple(code_review_commands)
        )
        self._declared = declared or DeclaredRunner()
        self._executor = executor or CleanGitEnvSubprocessExecutor()

    @classmethod
    def from_config(
        cls,
        config: Mapping[str, object],
        *,
        projects: ProjectStoreInterface | object,
        gates: GateRunnerInterface,
    ) -> SubprocessAutomatedReviewRunner:
        """Build a runner whose checks come from the project's stored config.

        Read the same way `max_cycle_dollars` and `skills_context` are: off the
        project record's `config` JSON, written by `vibey new` or the operator's
        VibeyProject spec. `vibey.toml` is never loaded at runtime, so it is not
        a route for this.
        """
        declared = DeclaredRunner.from_config(config)
        raw = config.get("review")
        if raw is None:
            return cls(projects=projects, gates=gates, declared=declared)
        if not isinstance(raw, Mapping):
            raise ValueError("review project config must be an object")
        code_review = None
        if raw.get("code_review_commands") is not None:
            code_review = cls._commands(raw, "code_review_commands", ())
        return cls(
            projects=projects,
            gates=gates,
            security_commands=cls._commands(
                raw, "security_commands", SubprocessAutomatedReviewRunner._DEFAULT_SECURITY
            ),
            code_review_commands=code_review,
            declared=declared,
        )

    @staticmethod
    def _commands(
        raw: Mapping[str, object],
        key: str,
        default: tuple[tuple[str, ...], ...],
    ) -> tuple[tuple[str, ...], ...]:
        """Validate one configured command list, or fall back to the default.

        An explicitly empty list is honoured: a project that gates a check
        elsewhere says so by configuring `[]`, which is not the same as saying
        nothing and inheriting the default.
        """
        value = raw.get(key)
        if value is None:
            return default
        if not isinstance(value, list):
            raise ValueError(f"review.{key} must be a list of command arrays")
        commands: list[tuple[str, ...]] = []
        for entry in value:
            if not isinstance(entry, list) or not entry:
                raise ValueError(f"review.{key} entries must be non-empty command arrays")
            if not all(isinstance(part, str) and part for part in entry):
                raise ValueError(f"review.{key} arguments must be non-empty strings")
            commands.append(tuple(entry))
        return tuple(commands)

    async def _changed(self, repo: Path, branch: str) -> tuple[str, ...] | None:
        """The files the build added or changed; None when that cannot be told. Asked of
        the repository by ref, never of the tree the engine's code has run in."""
        ownership = GitBranchOwnership(repo, executor=self._executor)
        base = (await ownership.read(branch)).base
        if base is None:
            return None
        result = await self._executor.execute(
            (
                "git",
                "-C",
                str(repo),
                "diff",
                "--name-only",
                "-z",
                "--no-ext-diff",
                "--no-textconv",
                "--diff-filter=ACMR",
                base,
                f"refs/heads/{branch}",
                "--",
            )
        )
        if result.returncode != 0:
            return None
        return tuple(name for name in result.stdout.split("\0") if name.strip())

    def _scoped(self, tree: Path, changed: Sequence[str]) -> list[tuple[tuple[str, ...], Path]]:
        """ruff over the changed Python files, each in the directory of the runner that
        owns it, so that directory's own settings apply."""
        directories = sorted(
            {r.working_directory for r in self._declared.every if r.working_directory},
            key=len,
            reverse=True,
        )
        grouped: dict[str, list[str]] = {}
        for name in changed:
            path = PurePosixPath(name)
            if path.suffix not in (".py", ".pyi") or path.parts[0] in self._MACHINERY_DIRS:
                continue
            owner = next((d for d in directories if path.is_relative_to(d)), "")
            grouped.setdefault(owner, []).append(str(path.relative_to(owner or ".")))
        return [
            (("ruff", "check", "--force-exclude", "--", *files), tree / owner)
            for owner, files in sorted(grouped.items())
        ]

    async def _code_reviews(
        self, repo: Path, tree: Path, branch: str
    ) -> list[tuple[tuple[str, ...], Path]]:
        """What to run and where. A project's own commands run as written; the default
        is narrowed to what was built, when that can be told."""
        if self._narrow and tree != repo:
            changed = await self._changed(repo, branch)
            if changed is not None:
                return self._scoped(tree, changed)
        return [(command, tree) for command in self._code_review_commands]

    async def _get_repo_path(self, project_id: UUID) -> Path:
        if hasattr(self._projects, "get"):
            proj = await self._projects.get(project_id)
            if proj is None:
                raise LookupError(f"unknown project {project_id}")
            return Path(proj.repo_path)
        raise LookupError(f"cannot resolve repo path for {project_id}")

    async def run_automated_reviews(
        self, project_id: UUID, cycle: int
    ) -> tuple[AutomatedFinding, ...]:
        repo_path = await self._get_repo_path(project_id)
        naming = WorktreeNaming(project_id, cycle)
        tree = repo_path / naming.worktree_subpath(Worktree.INTEGRATION_ITEM_ID)
        if not tree.is_dir():
            tree = repo_path
        findings: list[AutomatedFinding] = []
        unstarted: list[UnstartedCommand] = []

        for cmd in self._security_commands:
            result = await self._gates.run(cmd, cwd=tree)
            if not result.started and not GateProgram.made_by_the_work(result.program, str(tree)):
                unstarted.append(self._unstarted(cmd, result, tree))
            elif result.returncode != 0:
                detail = (result.stderr or result.stdout).strip()
                findings.append(
                    AutomatedFinding(
                        category="security",
                        text=f"Security check failed ({' '.join(cmd)}): {detail}",
                        severity=Severity.HIGH,
                        ambiguity=Ambiguity.CLEAR,
                    )
                )

        for cmd, cwd in await self._code_reviews(repo_path, tree, naming.integration_branch):
            result = await self._gates.run(cmd, cwd=cwd)
            if not result.started and not GateProgram.made_by_the_work(result.program, str(cwd)):
                unstarted.append(self._unstarted(cmd, result, cwd))
            elif result.returncode != 0:
                detail = (result.stderr or result.stdout).strip()
                findings.append(
                    AutomatedFinding(
                        category="code_review",
                        text=f"Code review check failed ({' '.join(cmd)}): {detail}",
                        severity=Severity.MEDIUM,
                        ambiguity=Ambiguity.CLEAR,
                    )
                )

        if command := self._declared.review_command:
            argv = tuple(shlex.split(command))
            runner = DeclaredRunnerRules().runner_for(self._declared, command)
            cwd = tree / runner.working_directory
            result = await self._gates.run(argv, cwd=cwd)
            if not result.started and not GateProgram.made_by_the_work(result.program, str(cwd)):
                unstarted.append(self._unstarted(argv, result, cwd))
            elif result.returncode != 0:
                detail = f"{result.stderr.strip()[-1500:]}\n{result.stdout.strip()[-1500:]}"
                findings.append(
                    AutomatedFinding(
                        category="code_review",
                        text=f"{Review.WHOLE_SUITE_FAILED} ({command}): {detail.strip()}",
                        severity=Severity.HIGH,
                        ambiguity=Ambiguity.CLEAR,
                    )
                )

        if unstarted:
            raise GateCommandUnstartable(tuple(unstarted))
        return tuple(findings)

    @staticmethod
    def _unstarted(cmd: tuple[str, ...], result: GateResult, cwd: Path) -> UnstartedCommand:
        return UnstartedCommand(
            subject="review check",
            command=shlex.join(cmd),
            program=result.program,
            directory=str(cwd),
            reason=result.stderr,
        )
