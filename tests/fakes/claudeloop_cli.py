# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fakes for the collaborators of `claudeloop run`: they record the call and answer from
the values they were given, so a test reaches one branch without patching an import."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from vibey.application.claudeloop.contracts.run_result import RunResult
from vibey.application.claudeloop.services.doctor_check import DoctorCheck
from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)
from vibey.domain.claudeloop.models.session_ref import SessionRef
from vibey.domain.claudeloop.services.applied_capabilities import AppliedCapabilities
from vibey.infrastructure.claudeloop.services.run_directory import RunDirectory
from vibey.infrastructure.claudeloop.services.runner_config import RunnerConfig


class ClaudeloopRunFakes:
    """One run's scripted collaborators. `failure`, `build_failure` and `ui_error` script the
    branches; `applied` is the capability snapshot the built context carries."""

    def __init__(
        self,
        root: Path,
        *,
        result: RunResult | None = None,
        failure: BaseException | None = None,
        build_failure: BaseException | None = None,
        applied: AppliedCapabilities | None = None,
        ui_error: str | None = None,
    ) -> None:
        self.run_dir = RunDirectory(root)
        self._result = result or RunResult(True, "done", None, 1, 0.0)
        self._failure = failure
        self._build_failure = build_failure
        self._applied = applied
        self._ui_error = ui_error
        self.configured_logging = 0
        self.config_loads: list[dict[str, Any]] = []
        self.parsed: list[Path] = []
        self.builds: list[dict[str, Any]] = []
        self.runs: list[Path] = []
        self.ui_runs = 0

    def composition(self) -> ClaudeloopComposition:
        return ClaudeloopComposition(
            configure_logging=self._configure_logging,
            load_config=self._load_config,
            parse_plan_file=self._parse_plan_file,
            build_runner=self._build_runner,
            run_from_plan_file=self._run_from_plan_file,
            run_stream_ui=self._run_stream_ui,
            start_ui_thread=self._start_ui_thread,
        )

    def _configure_logging(self, **kwargs: Any) -> None:
        self.configured_logging += 1

    def _load_config(self, **kwargs: Any) -> RunnerConfig:
        self.config_loads.append(kwargs)
        return RunnerConfig.load_config(**kwargs)

    def _parse_plan_file(self, path: Path) -> Any:
        self.parsed.append(path)
        return RunPlan.parse_plan_file(path)

    def _build_runner(self, **kwargs: Any) -> RunnerContext:
        self.builds.append(kwargs)
        if self._build_failure is not None:
            raise self._build_failure
        return RunnerContext(
            runner=object(),  # type: ignore[arg-type]
            gateway=object(),  # type: ignore[arg-type]
            run_dir=self.run_dir,
            run_id="test-run-1",
            trace_id="test-trace-1",
            applied=self._applied,
        )

    async def _run_from_plan_file(self, runner: object, plan: Path, **kwargs: Any) -> RunResult:
        self.runs.append(plan)
        if self._failure is not None:
            raise self._failure
        return self._result

    def _run_stream_ui(self, **kwargs: Any) -> None:
        self.ui_runs += 1
        if self._ui_error is not None:
            raise RuntimeError(self._ui_error)

    def _start_ui_thread(self, target: Callable[[], None]) -> None:
        target()


class ClaudeloopResumeFakes(ClaudeloopRunFakes):
    """`claudeloop resume`: the session lookup, the backend check and the resumed run.
    `ref`, `resolve_error` and `check_error` script the branches."""

    def __init__(
        self,
        root: Path,
        *,
        result: RunResult | None = None,
        ref: SessionRef | None = None,
        resolve_error: InvalidSessionSelectorError | None = None,
        check_error: Exception | None = None,
        ui_error: str | None = None,
    ) -> None:
        super().__init__(root, result=result, ui_error=ui_error)
        self._ref = ref
        self._resolve_error = resolve_error
        self._check_error = check_error
        self.resolved: list[str] = []
        self.checks: list[dict[str, Any]] = []
        self.resumes: list[str] = []

    def composition(self) -> ClaudeloopComposition:
        return replace(
            super().composition(),
            build_session_catalog=object,
            resolve_most_recent=self._resolve_most_recent,
            check_resume_backend=self._check_resume_backend,
            resume_explicit=self._resume_explicit,
        )

    def _resolve_most_recent(self, catalog: object, cwd: str) -> SessionRef:
        self.resolved.append(cwd)
        if self._resolve_error is not None:
            raise self._resolve_error
        assert self._ref is not None, "script `ref` or `resolve_error`"
        return self._ref

    def _check_resume_backend(self, **kwargs: Any) -> None:
        self.checks.append(kwargs)
        if self._check_error is not None:
            raise self._check_error

    async def _resume_explicit(self, runner: object, *, continue_prompt: str) -> RunResult:
        self.resumes.append(continue_prompt)
        return self._result


class ScriptedDoctor:
    """`claudeloop doctor`: answers with `checks` and records what it was asked."""

    def __init__(self, *checks: DoctorCheck) -> None:
        self._checks = list(checks)
        self.calls: list[dict[str, Any]] = []

    def composition(self) -> ClaudeloopComposition:
        return ClaudeloopComposition(
            build_doctor_environment=object,
            run_doctor=self._run_doctor,
        )

    def _run_doctor(self, env: object, **kwargs: Any) -> list[DoctorCheck]:
        self.calls.append(kwargs)
        return self._checks


class RecordingRunner:
    """The real composition root, with the session and logging setup replaced: records each
    built context and each run, so a test reads what the gateway was wired with."""

    def __init__(self, contexts: list[RunnerContext], sessions: list[Path]) -> None:
        self._contexts = contexts
        self._sessions = sessions

    def composition(self) -> ClaudeloopComposition:
        return ClaudeloopComposition(
            configure_logging=self._configure_logging,
            build_runner=self._build_runner,
            run_from_plan_file=self._run_from_plan_file,
        )

    def _configure_logging(self, **kwargs: Any) -> None:
        return None

    def _build_runner(self, **kwargs: Any) -> RunnerContext:
        context = RunnerContext.build_runner(**kwargs)
        self._contexts.append(context)
        return context

    async def _run_from_plan_file(self, runner: object, plan: Path, **kwargs: Any) -> RunResult:
        self._sessions.append(plan)
        return RunResult(True, "done", None, 1, 0.0)
