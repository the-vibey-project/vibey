# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh cover-changed`: run the affected tests, report the changed lines nothing covers.

The 100% branch floor is checked over a whole layer at push time. This checks it where the
code is being written: it selects the tests the change can affect (`vibey-gh test-impact`,
FULL for any doubt), runs them with branch coverage, and then looks at the CHANGED lines and
branches only. Every added or modified executable line that did not run, and every branch of
a changed line that was not taken, is printed as `path:line  uncovered (...)`; the exit status
is 1 when there are any.

The changed lines are the new-side line numbers of `git diff -U0` against the merge base of
the base revision, working tree included, so they are the numbers an editor shows. Which lines
are executable, and which are excluded by a pragma, is coverage.py's answer, never this
module's: `coverage json` already applies the project's `exclude_lines`, so a
`# pragma: no cover` the repository uses is honoured here exactly as in its own gates.

`--data FILE` judges the changed lines against coverage that a run already recorded, and runs
nothing: the release level's diff gate over the full suite's data.

`--files` is the editor-hook form: only those files, only the tests mapped to them, none of
the always-run meta tests, and no whole-layer report. The tests run under the project's own
pytest configuration, so its parallelism (`-n auto`) is the project's choice.

Exit status: 0 covered, 1 something uncovered or the selected tests failed, 2 the check
itself could not be made (no diff, no coverage data).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections.abc import Mapping, Sequence
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.command_result import CommandResult
from vibey.infrastructure.gh.models.git_error import GitError
from vibey.infrastructure.gh.models.impact_map_error import ImpactMapError
from vibey.infrastructure.gh.models.impact_report import ImpactReport
from vibey.infrastructure.gh.services.impact_wiring import ImpactWiring
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.services.interfaces.cover_changed_command_interface import (
    CoverChangedCommandInterface,
)
from vibey.infrastructure.gh.services.selection import Selection
from vibey.infrastructure.gh.services.subprocess_runner import SubprocessRunner


class CoverChangedCommand(CoverChangedCommandInterface):
    """Implements `CoverChangedCommandInterface`."""

    WORK_DIR = Path(".vibey/cover-changed")

    def __init__(
        self,
        wiring: ImpactWiring,
        *,
        runner: CommandRunnerInterface,
        python: str = sys.executable,
    ) -> None:
        self._wiring = wiring
        self._runner = runner
        self._python = python

    # ------------------------------------------------------------------ the command

    def run(
        self,
        *,
        base: str,
        files: Sequence[str] | None,
        fmt: str,
        run_selection: bool = False,
        data: Path | None = None,
    ) -> int:
        wiring = self._wiring
        try:
            lines = self._changed(base, files)
        except GitError as exc:
            return self._finish(ImpactReport(False, message=str(exc)), fmt, 2)
        selection = wiring.planner.plan(base=base, only=files, always=files is None)
        if data is not None:
            return self._judge(lines, selection, data, fmt)
        if not lines:
            if run_selection:
                return self._run_only(selection, fmt)
            return self._finish(ImpactReport(True, message="no changed source lines"), fmt, 0)
        work = wiring.root / CoverChangedCommand.WORK_DIR
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        try:
            return self._check(lines, selection, work, fmt)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _run_only(self, selection: Selection, fmt: str) -> int:
        """No changed source line to judge, but a push or a pull request must still run what its
        change selects: a test edited alone, a `pyproject.toml`, a workflow. A check that ran
        nothing would pass, and a required check that passes without running is the failure the
        tiers are built to prevent."""
        work = self._wiring.root / CoverChangedCommand.WORK_DIR
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        try:
            ran = self._pytest(selection, work / "coverage")
        finally:
            shutil.rmtree(work, ignore_errors=True)
        how = "the full suite" if selection.full else f"{len(selection.targets)} test files"
        if ran.returncode:
            print(self._wiring.tail(ran), file=sys.stderr)
            message = f"the selected tests failed (pytest exit {ran.returncode}; {how})"
            return self._finish(ImpactReport(False, selection=selection, message=message), fmt, 1)
        message = f"no changed source lines; ran {how}"
        return self._finish(ImpactReport(True, selection=selection, message=message), fmt, 0)

    def _check(
        self, lines: Mapping[str, frozenset[int]], selection: Selection, work: Path, fmt: str
    ) -> int:
        data = work / "coverage"
        ran = self._pytest(selection, data)
        if ran.returncode:
            print(self._wiring.tail(ran), file=sys.stderr)
            message = f"the selected tests failed (pytest exit {ran.returncode})"
            return self._finish(ImpactReport(False, selection=selection, message=message), fmt, 1)
        return self._report(lines, selection, data, work, fmt)

    def _report(
        self,
        lines: Mapping[str, frozenset[int]],
        selection: Selection,
        data: Path,
        work: Path,
        fmt: str,
    ) -> int:
        try:
            measured = self._measured(data, work / "coverage.json")
        except ImpactMapError as exc:
            return self._finish(ImpactReport(False, selection=selection, message=str(exc)), fmt, 2)
        report = self._evaluate(lines, measured, selection)
        return self._finish(report, fmt, 0 if report.ok else (1 if report.uncovered else 2))

    def _judge(
        self, lines: Mapping[str, frozenset[int]], selection: Selection, data: Path, fmt: str
    ) -> int:
        """`--data`: the tests already ran (the full suite); only the changed lines are judged."""
        if not lines:
            return self._finish(ImpactReport(True, message="no changed source lines"), fmt, 0)
        source = self._wiring.root / data
        if not source.is_file():
            message = f"there is no coverage data at {data}"
            return self._finish(ImpactReport(False, message=message), fmt, 2)
        work = self._wiring.root / CoverChangedCommand.WORK_DIR
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        try:
            return self._report(lines, selection, source, work, fmt)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    # ------------------------------------------------------------------ what changed

    def _changed(self, base: str, files: Sequence[str] | None) -> dict[str, frozenset[int]]:
        view = self._wiring.view
        wanted = None if files is None else {view.relative(path) for path in files}
        return {
            path: numbers
            for path, numbers in view.changed_lines(base).items()
            if self._is_source(path) and (wanted is None or path in wanted)
        }

    def _is_source(self, path: str) -> bool:
        config = self._wiring.config
        name = path.rsplit("/", 1)[-1]
        under = path.startswith(tuple(f"{root.rstrip('/')}/" for root in config.source_roots))
        tested = any(fnmatchcase(name, glob) for glob in config.test_file_globs)
        return name.endswith(".py") and under and not tested

    # ------------------------------------------------------------------ the tests and coverage

    def _pytest(self, selection: Selection, data: Path) -> CommandResult:
        # A full selection runs the project's whole suite (no paths). A selection that names
        # nothing still needs coverage data to say which lines are executable, so it only
        # collects: the source files are then measured but nothing executes them, and every
        # changed line is reported, which is the truth.
        paths = [] if selection.full else list(selection.targets)
        if selection.full:
            # Said now, not in the summary: a job cancelled at its time limit never gets there.
            why = "; ".join(selection.reasons)
            print(
                f"vibey-gh: cover-changed: running the full suite: {why}",
                file=sys.stderr,
                flush=True,
            )
        collect = [] if selection.full or paths else ["--collect-only"]
        argv = [
            self._python,
            "-m",
            "pytest",
            *self._wiring.config.run_args,
            "--cov",
            "--cov-branch",
            "--cov-report=",
            *collect,
            *paths,
        ]
        # Serialised, not queued: this measurement reads the data file it names, and a queued run
        # may answer from the record and hands its child no coverage environment (#748).
        env = {"COVERAGE_FILE": str(data), "VIBEY_HARNESS_ROUTE": "locked"}
        return self._runner.run(argv, self._wiring.root, env)

    def _measured(self, data: Path, out: Path) -> dict[str, Mapping[str, Any]]:
        argv = [self._python, "-m", "coverage", "json", "--data-file", str(data), "-o", str(out)]
        done = self._runner.run(argv, self._wiring.root)
        if done.returncode:
            raise ImpactMapError(f"`coverage json` failed ({done.returncode}): {done.output}")
        try:
            files = json.loads(out.read_text(encoding="utf-8"))["files"]
        except (OSError, ValueError, KeyError) as exc:
            raise ImpactMapError(f"the coverage report cannot be read: {exc!r}") from exc
        view = self._wiring.view
        return {view.relative(path): record for path, record in files.items()}

    # ------------------------------------------------------------------ the verdict

    @staticmethod
    def _evaluate(
        lines: Mapping[str, frozenset[int]],
        measured: Mapping[str, Mapping[str, Any]],
        selection: Selection,
    ) -> ImpactReport:
        uncovered: list[Mapping[str, object]] = []
        checked: list[str] = []
        unmeasured: list[str] = []
        n_lines = n_branches = 0
        for path in sorted(lines):
            record = measured.get(path)
            if record is None:
                unmeasured.append(path)
                continue
            checked.append(path)
            changed = lines[path]
            missing = set(record["missing_lines"])
            n_lines += len(changed & (set(record["executed_lines"]) | missing))
            for number in sorted(changed & missing):
                uncovered.append({"path": path, "line": number, "kind": "line"})
            arcs = [*record["executed_branches"], *record["missing_branches"]]
            n_branches += sum(1 for origin, _ in arcs if origin in changed)
            for origin, target in sorted(record["missing_branches"]):
                if origin in changed and origin not in missing:
                    uncovered.append(
                        {"path": path, "line": origin, "kind": "branch", "target": target}
                    )
        nothing = "none of the changed files is measured by this suite's coverage configuration"
        return ImpactReport(
            ok=not uncovered and bool(checked),
            message="" if checked else nothing,
            uncovered=tuple(uncovered),
            checked=tuple(checked),
            unmeasured=tuple(unmeasured),
            lines=n_lines,
            branches=n_branches,
            selection=selection,
        )

    @staticmethod
    def _describe(item: Mapping[str, object]) -> str:
        if item["kind"] == "line":
            return "uncovered (line not executed)"
        target = int(str(item["target"]))
        where = f"line {target}" if target > 0 else "exit"
        return f"uncovered (branch to {where} not taken)"

    @classmethod
    def _finish(cls, report: ImpactReport, fmt: str, code: int) -> int:
        if fmt == "json":
            print(
                json.dumps(
                    {
                        "ok": report.ok,
                        "exit": code,
                        "message": report.message,
                        "lines": report.lines,
                        "branches": report.branches,
                        "checked": list(report.checked),
                        "unmeasured": list(report.unmeasured),
                        "uncovered": list(report.uncovered),
                        "selection": report.selection.as_json() if report.selection else None,
                    }
                )
            )
            return code
        for item in report.uncovered:
            print(f"{item['path']}:{item['line']}  {cls._describe(item)}")
        for path in report.unmeasured:
            print(f"vibey-gh: cover-changed: not measured by this suite: {path}", file=sys.stderr)
        print(cls._summary(report, code))
        return code

    @staticmethod
    def _summary(report: ImpactReport, code: int) -> str:
        head = "vibey-gh: cover-changed:"
        if report.message:
            return f"{head} {'ok' if report.ok else 'failed'}: {report.message}"
        selection = report.selection
        if selection is None:
            how = "no tests"
        else:
            how = "the full suite" if selection.full else f"{len(selection.targets)} test files"
        scope = f"{report.lines} changed lines and {report.branches} branches in "
        scope += f"{len(report.checked)} files"
        if code:
            return f"{head} {len(report.uncovered)} uncovered of {scope} ({how})"
        return f"{head} ok: {scope} covered ({how})"

    # ------------------------------------------------------------------ the command line

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("--base", help="the base revision (default: `[select] default_base`)")
        parser.add_argument(
            "--files",
            nargs="+",
            metavar="FILE",
            help="only these files, only the tests mapped to them (the editor-hook form)",
        )
        parser.add_argument(
            "--run-selection",
            action="store_true",
            help="with no changed source line to judge, still run the selected tests (a hook or "
            "a required check must never pass having run nothing)",
        )
        parser.add_argument(
            "--data",
            type=Path,
            help="judge against this coverage data file (a run that already happened); run no tests",
        )
        parser.add_argument("--json", action="store_true", help="one JSON object")
        parser.add_argument("--checkout", type=Path, help="the repository root (default: here)")
        parser.add_argument("--config", type=Path, help="the policy file")
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        root = (args.checkout or InfrastructureGhConfig.find_root()).resolve()
        runner = SubprocessRunner()
        fmt = "json" if args.json else "plain"
        try:
            wiring = ImpactWiring.at(root, config_file=args.config, runner=runner)
        except ValueError as exc:
            report = ImpactReport(False, message=f"the policy file is unusable: {exc}")
            return cls._finish(report, fmt, 2)
        command = cls(wiring, runner=runner)
        return command.run(
            base=args.base or wiring.config.default_base,
            files=args.files,
            fmt=fmt,
            run_selection=args.run_selection,
            data=args.data,
        )
