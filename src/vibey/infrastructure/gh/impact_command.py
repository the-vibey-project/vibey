# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh test-impact build` and `select`: the affected-tests map and what it selects.

Tooling only. Nothing here is wired into a hook, a workflow or a required check; it prints a
decision and, for `build`, writes the gitignored cache file `.vibey/test-impact.json`.

`build` runs the project's suite ONCE under `pytest --cov --cov-context=test`, so every
executed line is recorded with the test that executed it, and folds that into
`{source file: [test files]}`. It needs the project's own pytest, pytest-cov and coverage
(the suite is already measured with them); vibey-gh itself stays dependency-free. The map is
safe to delete and cheap to rebuild at the next full run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.config import find_root
from vibey.infrastructure.gh.contributor_setup import SubprocessRunner
from vibey.infrastructure.gh.impact_git import RepoView
from vibey.infrastructure.gh.impact_map import CONFIG_FILE, ImpactConfigLoader, ImpactMapStore
from vibey.infrastructure.gh.impact_select import ImpactPlanner, ImpactSelector
from vibey.infrastructure.gh.interfaces.command_runner_interface import (
    CommandResult,
    CommandRunnerInterface,
)
from vibey.infrastructure.gh.interfaces.impact_interface import (
    GitError,
    ImpactCommandInterface,
    ImpactConfig,
    ImpactMapError,
    Selection,
)

__all__ = ["ImpactCommand", "ImpactWiring"]

# Where the instrumented run's scratch data lives: inside the checkout (gitignored, `.vibey/`),
# on durable storage, so a reboot cannot take a half-finished build with it.
WORK_DIR = Path(".vibey/test-impact-build")
_OUTPUT_TAIL = 40


@dataclass(frozen=True)
class ImpactWiring:
    """Everything one command needs, built once from a checkout and a policy file."""

    root: Path
    config: ImpactConfig
    view: RepoView
    store: ImpactMapStore
    selector: ImpactSelector
    planner: ImpactPlanner

    @classmethod
    def at(
        cls,
        root: Path,
        *,
        config_file: Path | None = None,
        runner: CommandRunnerInterface | None = None,
    ) -> ImpactWiring:
        """Raises `ValueError` when the policy file is malformed."""
        config = ImpactConfigLoader.load(config_file or root / CONFIG_FILE)
        view = RepoView(root, runner=runner)
        store = ImpactMapStore(view=view, config=config)
        selector = ImpactSelector(config, view)
        planner = ImpactPlanner(root=root, config=config, view=view, store=store, selector=selector)
        return cls(root, config, view, store, selector, planner)

    @staticmethod
    def tail(done: CommandResult) -> str:
        """The end of a command's output: enough to see why it stopped, never a flood."""
        return "\n".join(done.output.splitlines()[-_OUTPUT_TAIL:])


class ImpactCommand(ImpactCommandInterface):
    """Implements `ImpactCommandInterface`."""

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

    # ------------------------------------------------------------------ build

    def build(self, *, extra_args: Sequence[str] = (), from_data: Path | None = None) -> int:
        wiring = self._wiring
        try:
            commit = wiring.view.head()
            dirty = wiring.view.is_dirty()
        except GitError as exc:
            print(f"vibey-gh: test-impact: {exc}", file=sys.stderr)
            return 1
        if from_data is not None:
            # The suite already ran, under `--cov-context=test`, in a step that judged its
            # result (CI's full tier, which also applies the floors to the same data): fold that
            # data into the map and run nothing. A run is never repeated just to be mapped.
            try:
                return self._write(CommandResult(0), wiring.root / from_data, commit, dirty)
            except ImpactMapError as exc:
                print(f"vibey-gh: test-impact: {exc}", file=sys.stderr)
                return 1
        work = wiring.root / WORK_DIR
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        data = work / "coverage"
        argv = [
            self._python,
            "-m",
            "pytest",
            *wiring.config.run_args,
            "--cov",
            "--cov-branch",
            "--cov-context=test",
            "--cov-report=",
            *extra_args,
        ]
        # The map is one context per test, switched at run time. coverage's `sys.monitoring`
        # core (the default on Python 3.14) switches a line's event off after its first hit and
        # so records a line under only the FIRST test that ran it: a shared module would map to
        # one test and the selector would under-select. The C tracer reports every hit.
        env = {"COVERAGE_FILE": str(data), "COVERAGE_CORE": "ctrace"}
        done = self._runner.run(argv, wiring.root, env)
        try:
            return self._write(done, data, commit, dirty)
        except ImpactMapError as exc:
            print(f"vibey-gh: test-impact: {exc}", file=sys.stderr)
            return 1
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _write(self, done: CommandResult, data: Path, commit: str, dirty: bool) -> int:
        wiring = self._wiring
        # 0 is a pass and 1 is "some tests failed": both ran the suite, so the contexts are
        # whole. 2 and above (interrupted, internal error, usage, nothing collected, not
        # startable) mean the run is not a faithful picture, and a map from it would be a lie.
        if done.returncode > 1:
            print(
                f"vibey-gh: test-impact: the instrumented run stopped (pytest exit "
                f"{done.returncode}), so no map was written:\n{wiring.tail(done)}",
                file=sys.stderr,
            )
            return 1
        impact = wiring.store.from_coverage(
            data, root=wiring.root, commit=commit, dirty=dirty, returncode=done.returncode
        )
        target = wiring.root / wiring.config.map_path
        wiring.store.write(impact, target)
        note = " (a dirty tree: `select` will refuse this map)" if dirty else ""
        failed = " (some tests failed in the run)" if done.returncode else ""
        print(
            f"vibey-gh: test-impact: wrote {wiring.config.map_path}: {len(impact.sources)} source "
            f"files, commit {commit[:9]}{note}{failed}"
        )
        return 0

    # ------------------------------------------------------------------ select

    def select(self, *, base: str, fmt: str) -> int:
        self.emit(self._wiring.planner.plan(base=base), fmt)
        return 0

    @staticmethod
    def emit(selection: Selection, fmt: str) -> None:
        """`--json`: one object. Plain: `FULL` or the test paths, one per line; the reasons go
        to stderr, so a shell can pipe the selection and a person still reads why."""
        if fmt == "json":
            print(json.dumps(selection.as_json()))
            return
        for reason in selection.reasons:
            tier = "FULL" if selection.full else "selected"
            print(f"vibey-gh: test-impact: {tier}: {reason}", file=sys.stderr)
        print("FULL" if selection.full else "\n".join(selection.targets))

    # ------------------------------------------------------------------ the command line

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        actions = parser.add_subparsers(dest="impact_action", required=True)
        build = actions.add_parser(
            "build", help="run the suite once with coverage contexts and write the map"
        )
        select = actions.add_parser(
            "select", help="print the test files a change can affect, or FULL for any doubt"
        )
        build.add_argument(
            "--from-data",
            type=Path,
            metavar="FILE",
            help="fold this coverage data file, recorded with `--cov-context=test`, into the "
            "map instead of running the suite",
        )
        select.add_argument("--base", help="the base revision (default: `[select] default_base`)")
        select.add_argument("--json", action="store_true", help="one JSON object, not paths")
        for each in (build, select):
            each.add_argument("--checkout", type=Path, help="the repository root (default: here)")
            each.add_argument("--config", type=Path, help="the policy file")
        build.add_argument(
            "pytest_args",
            nargs=argparse.REMAINDER,
            help="after `--`: extra arguments for the instrumented pytest run",
        )
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        root = (args.checkout or find_root()).resolve()
        runner = SubprocessRunner()
        try:
            wiring = ImpactWiring.at(root, config_file=args.config, runner=runner)
        except ValueError as exc:
            if args.impact_action == "select":
                fmt = "json" if args.json else "plain"
                cls.emit(Selection(True, (f"the policy file is unusable: {exc}",)), fmt)
                return 0
            print(f"vibey-gh: test-impact: the policy file is unusable: {exc}", file=sys.stderr)
            return 2
        command = cls(wiring, runner=runner)
        if args.impact_action == "build":
            extra = args.pytest_args[1:] if args.pytest_args[:1] == ["--"] else args.pytest_args
            return command.build(extra_args=extra, from_data=args.from_data)
        return command.select(
            base=args.base or wiring.config.default_base, fmt="json" if args.json else "plain"
        )
