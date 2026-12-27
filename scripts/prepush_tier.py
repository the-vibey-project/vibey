# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The pre-push hook: the `push` level of the graduated gate ladder (ADR-0120).

    uv run --extra dev python scripts/prepush_tier.py   # what `git push` runs
    VIBEY_PREPUSH_FULL=1 git push                       # force the release level locally

WHAT a push runs is not written here. It is `[gates]` in `.vibey-gh.toml`: the level the
`pre-push` trigger names, and the local commands of its checks (which include every check of
the levels below it). This script chooses among them for the change being pushed (`when` and
`unless` globs), and runs them:

- checks with no `after` run at the same time, so the static checks cost no time beside the
  tests; the check marked `stream` shows its output as it runs, the others print theirs when
  they finish;
- a check with `after` waits for the earlier wave to pass;
- every failure of a wave is reported, not only the first.

A push never passes having run nothing: the selected tests always run, and a base that does
not exist runs the release level.

The map. `vibey-gh test-impact select` needs the affected-tests map (`.vibey/test-impact.json`, a
gitignored cache). Without one, or with a stale one, the selection is FULL and this hook says so and
prints the one command that builds it. It does not build the map itself: a build is a whole instrumented
suite run, so doing it inside every push that lacks a map would make the first push the slowest and
hide why. The map must be built on a clean tree at a commit that is an ancestor of the base.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from vibey.infrastructure.gh.models.gate_check import GateCheck
from vibey.infrastructure.gh.services.gate_ladder_service import GateLadderService

try:
    from scripts.interfaces.prepush_tier_interface import (
        PrePushTierInterface,
        TierResult,
        TierRunnerInterface,
        TierStep,
    )
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.prepush_tier_interface import (  # type: ignore[import-not-found,no-redef]
        PrePushTierInterface,
        TierResult,
        TierRunnerInterface,
        TierStep,
    )

REPO = Path(__file__).resolve().parents[1]
FORCE_ENV = "VIBEY_PREPUSH_FULL"
DEFAULT_BASE = "origin/develop"
MAP_PATH = ".vibey/test-impact.json"
BUILD_COMMAND = "uv run --extra dev vibey-gh test-impact build"
UV = ["uv", "run", "--extra", "dev"]


class SubprocessTierRunner(TierRunnerInterface):
    """Runs a command from the repository root; `capture` returns its output instead of showing it."""

    def __init__(self, cwd: Path = REPO) -> None:
        self._cwd = cwd

    def run(self, argv: Sequence[str], *, capture: bool = False) -> TierResult:
        done = subprocess.run(
            list(argv),
            cwd=self._cwd,
            check=False,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.STDOUT if capture else None,
        )
        return TierResult(done.returncode, done.stdout or "")


class PrePushTier(PrePushTierInterface):
    """Implements `PrePushTierInterface`."""

    def __init__(
        self,
        *,
        root: Path = REPO,
        env: Mapping[str, str] | None = None,
        runner: TierRunnerInterface | None = None,
        clock: Callable[[], float] | None = None,
        ladder: GateLadderService | None = None,
    ) -> None:
        self._root = root
        self._env = os.environ if env is None else env
        self._runner = runner or SubprocessTierRunner(root)
        self._clock = clock or time.monotonic
        self._ladder = ladder or GateLadderService.load(REPO / GateLadderService.FILE)

    # ------------------------------------------------------------------ what a push is measured against

    def base(self) -> tuple[str | None, str]:
        upstream = self._runner.run(
            ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
            capture=True,
        )
        candidate = upstream.output.strip() if upstream.returncode == 0 else DEFAULT_BASE
        found = self._runner.run(
            ["git", "rev-parse", "--verify", "--quiet", candidate], capture=True
        )
        if found.returncode == 0:
            return candidate, ""
        return None, f"the base {candidate!r} does not exist in this clone (`git fetch origin`)"

    def select(self, base: str) -> Mapping[str, object] | None:
        done = self._runner.run(
            [*UV, "vibey-gh", "test-impact", "select", "--base", base, "--json"], capture=True
        )
        if done.returncode:
            return None
        # The reasons go to stderr and are merged into the capture; the JSON is the last line.
        for line in reversed(done.output.strip().splitlines()):
            try:
                parsed = json.loads(line)
            except ValueError:
                continue
            return parsed if isinstance(parsed, dict) else None
        return None

    # ------------------------------------------------------------------ the steps

    def steps(self, base: str | None, selection: Mapping[str, object] | None) -> list[TierStep]:
        forced = self._forced()
        full = base is None or forced
        trigger = "pull-request-release" if full else "pre-push"
        checks = self._ladder.checks(self._ladder.ladder.triggers[trigger])
        changed = None if full else self._changed(selection)
        stood = {name for check in checks for name in check.stands_for}
        waves: dict[str, int] = {}
        planned: list[TierStep] = []
        for check in checks:
            waves[check.id] = waves.get(check.after, -1) + 1 if check.after else 0
            if check.id in stood or not self._ladder.applies(check, changed):
                continue
            planned.extend(self._commands(check, base, waves[check.id]))
        return planned

    @staticmethod
    def _commands(check: GateCheck, base: str | None, wave: int) -> list[TierStep]:
        if base is None and any("{base}" in part for argv in check.local for part in argv):
            return []  # there is no revision to diff against
        several = len(check.local) > 1
        return [
            TierStep(
                f"{check.id} ({number}/{len(check.local)})" if several else check.id,
                tuple(part.replace("{base}", base or "") for part in argv),
                wave,
                check.stream,
            )
            for number, argv in enumerate(check.local, start=1)
        ]

    @staticmethod
    def _changed(selection: Mapping[str, object] | None) -> list[str] | None:
        if selection is None:
            return None
        changed = selection.get("changed")
        return [str(path) for path in changed] if isinstance(changed, list) else None

    def _forced(self) -> bool:
        return self._env.get(FORCE_ENV, "").strip().lower() not in ("", "0", "false", "no")

    # ------------------------------------------------------------------ the run

    def run(self) -> int:
        began = self._clock()
        base, why = self.base()
        if self._forced():
            print(f"pre-push: {FORCE_ENV} is set: the release level, locally")
            selection = None
        else:
            selection = self.select(base) if base else None
            print(self._announce(base, why, selection))
        plan = self.steps(base, selection)
        for wave in sorted({step.wave for step in plan}):
            code = self._wave([step for step in plan if step.wave == wave])
            if code:
                return code
        print(f"pre-push: ok ({self._clock() - began:.1f}s)")
        return 0

    def _wave(self, steps: Sequence[TierStep]) -> int:
        """Run one wave at once and report every failure in it, in plan order."""
        print(f"pre-push: {', '.join(step.name for step in steps)}", flush=True)
        started = self._clock()
        with ThreadPoolExecutor(max_workers=len(steps)) as pool:
            results = list(pool.map(self._one, steps))
        failed = 0
        for step, result in zip(steps, results, strict=True):
            if result.output:
                print(f"---- {step.name}\n{result.output.rstrip()}", flush=True)
            if not result.returncode:
                continue
            took = self._clock() - started
            print(
                f"pre-push: {step.name} FAILED (exit {result.returncode}, {took:.1f}s)",
                file=sys.stderr,
            )
            failed = failed or (result.returncode if result.returncode > 0 else 1)
        if failed and not self._forced():
            print(
                f"pre-push: {FORCE_ENV}=1 forces the release level; `git push --no-verify` skips this hook (CI still gates)",
                file=sys.stderr,
            )
        return failed

    def _one(self, step: TierStep) -> TierResult:
        return self._runner.run(step.argv, capture=not step.stream)

    def _announce(self, base: str | None, why: str, selection: Mapping[str, object] | None) -> str:
        if base is None:
            return f"pre-push: {why}; running the release level"
        if selection is None:
            return f"pre-push against {base}: the selection could not be read; the full suite runs"
        if selection.get("full"):
            reasons = selection.get("reasons")
            first = str(reasons[0]) if isinstance(reasons, list) and reasons else "a doubt"
            hint = ""
            if not (self._root / MAP_PATH).is_file():
                hint = f"\n  no affected-tests map: build one so later pushes run only what they affect:\n    {BUILD_COMMAND}"
            return f"pre-push against {base}: FULL suite ({first}){hint}"
        targets = selection.get("targets")
        count = len(targets) if isinstance(targets, list) else 0
        return f"pre-push against {base}: {count} affected test files"


# A bare function because it is this script's `__main__` entry point (ADR-0016).
def main() -> int:
    return PrePushTier().run()


if __name__ == "__main__":
    sys.exit(main())
