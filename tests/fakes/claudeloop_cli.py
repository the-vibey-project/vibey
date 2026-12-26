# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fakes for the collaborators of `claudeloop run`: they record the call and answer from
the values they were given, so a test reaches one branch without patching an import."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from vibey.application.claudeloop.contracts.run_result import RunResult
from vibey.application.claudeloop.services.run_plan import RunPlan
from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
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
