# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Infrastructure runner for automated security and code review checks."""

from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence
from pathlib import Path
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
from vibey.domain.engine.models.severity import Severity
from vibey.domain.engine.services.gate_program import GateProgram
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
        code_review_commands: Sequence[tuple[str, ...]] = _DEFAULT_CODE_REVIEW,
    ) -> None:
        self._projects = projects
        self._gates = gates
        self._security_commands = tuple(security_commands)
        self._code_review_commands = tuple(code_review_commands)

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
        raw = config.get("review")
        if raw is None:
            return cls(projects=projects, gates=gates)
        if not isinstance(raw, Mapping):
            raise ValueError("review project config must be an object")
        return cls(
            projects=projects,
            gates=gates,
            security_commands=cls._commands(
                raw, "security_commands", SubprocessAutomatedReviewRunner._DEFAULT_SECURITY
            ),
            code_review_commands=cls._commands(
                raw, "code_review_commands", SubprocessAutomatedReviewRunner._DEFAULT_CODE_REVIEW
            ),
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
        findings: list[AutomatedFinding] = []
        unstarted: list[UnstartedCommand] = []

        for cmd in self._security_commands:
            result = await self._gates.run(cmd, cwd=repo_path)
            if not result.started and not GateProgram.made_by_the_work(
                result.program, str(repo_path)
            ):
                unstarted.append(self._unstarted(cmd, result, repo_path))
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

        for cmd in self._code_review_commands:
            result = await self._gates.run(cmd, cwd=repo_path)
            if not result.started and not GateProgram.made_by_the_work(
                result.program, str(repo_path)
            ):
                unstarted.append(self._unstarted(cmd, result, repo_path))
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
