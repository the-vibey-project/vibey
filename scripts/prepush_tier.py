# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The pre-push hook: tier T1 of docs/plans/test-tiers.md.

    python3 scripts/prepush_tier.py            # what `git push` runs (the pre-commit framework calls it)
    VIBEY_PREPUSH_FULL=1 git push              # force the full tier locally

A push asks for what its own change can break, not for the whole repository:

- `lint-imports`, always (seconds);
- `mypy --strict src/vibey` when a file under it (or a config) changed, `scripts/static_gates.py`
  when any other Python changed: mypy's incremental cache keeps both to seconds on a warm tree;
- for each workspace tenant the push touches (`src/vibey_tools/<x>`, `src/vibey_runners/<x>`), that
  tenant's own suite, whose own 100% floor gates it (ADR-0022): the root coverage configuration
  measures `src/vibey` alone, so a push whose every change lives in a tenant has nothing for
  `cover-changed` to measure and skips it;
- `vibey-gh cover-changed --run-selection`: the tests the change can affect (`vibey-gh test-impact
  select`, the FULL suite for any doubt) run with branch coverage, and every changed line or branch
  nothing covers fails the push. `--run-selection` means a push whose diff holds no changed source
  line (a test edited alone, a `pyproject.toml`) still runs what it selects: a push never passes
  having run nothing.

What is NOT here any more, and where it went: the four whole-layer 100% floors, bandit and pip-audit.
They are enforced by the `gates` job on a merge to `main`, a push to `develop`, the nightly and a
dispatch, and on any pull request the affected-tests selection cannot narrow (ADR-0023, amended
2026-12-19). `VIBEY_PREPUSH_FULL=1` runs them here as well, as this hook used to on every push.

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
from pathlib import Path

try:
    from scripts.interfaces.prepush_tier_interface import (
        PrePushTierInterface,
        TierResult,
        TierRunnerInterface,
    )
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.prepush_tier_interface import (  # type: ignore[import-not-found,no-redef]
        PrePushTierInterface,
        TierResult,
        TierRunnerInterface,
    )

REPO = Path(__file__).resolve().parents[1]
FORCE_ENV = "VIBEY_PREPUSH_FULL"
DEFAULT_BASE = "origin/develop"
MAP_PATH = ".vibey/test-impact.json"
BUILD_COMMAND = "uv run --extra dev vibey-gh test-impact build"
UV = ["uv", "run", "--extra", "dev"]
LAYERS = ("domain", "application", "infrastructure", "cli")
TENANT_PARENTS = ("vibey_tools", "vibey_runners")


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
    ) -> None:
        self._root = root
        self._env = os.environ if env is None else env
        self._runner = runner or SubprocessTierRunner(root)
        self._clock = clock or time.monotonic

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

    def steps(
        self, base: str | None, selection: Mapping[str, object] | None
    ) -> list[tuple[str, list[str]]]:
        if base is None or self._forced():
            return self._full_steps()
        changed = self._changed(selection)
        planned: list[tuple[str, list[str]]] = [
            ("import-linter onion contract", [*UV, "lint-imports"])
        ]
        if changed is None or any(
            self._is_vibey_python(path) or path == "pyproject.toml" for path in changed
        ):
            planned.append(("mypy --strict src/vibey", [*UV, "mypy", "--strict", "src/vibey"]))
        if changed is None or any(
            path.endswith(".py") and not path.startswith("src/vibey/") or path == "pyproject.toml"
            for path in changed
        ):
            planned.append(
                (
                    "mypy --strict on the other declared trees",
                    [*UV, "python", "scripts/static_gates.py"],
                )
            )
        tenants = self._tenants(changed)
        planned.extend(
            (
                f"tenant {tenant}: its own suite and coverage floor",
                [
                    *UV,
                    "--directory",
                    tenant,
                    "python",
                    "-m",
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                ],
            )
            for tenant in tenants
        )
        # The root coverage configuration measures `src/vibey` alone, so `cover-changed`
        # fails a push whose every change lives in a tenant (it has nothing to measure). The
        # tenant's own suite above is that push's gate.
        if changed is None or not tenants or any(not self._in_tenant(path) for path in changed):
            planned.append(
                (
                    "affected tests and changed-line coverage",
                    [*UV, "vibey-gh", "cover-changed", "--base", base, "--run-selection"],
                )
            )
        return planned

    @staticmethod
    def _tenant_of(path: str) -> str | None:
        """The workspace tenant a path lives in (`src/vibey_tools/<x>`, `src/vibey_runners/<x>`).

        Tenants keep their own suite and 100% floor (ADR-0022); the member globs are those of
        `[tool.uv.workspace]`. A file directly under the parent directory is no tenant's.
        """
        parts = path.split("/")
        if len(parts) > 3 and parts[0] == "src" and parts[1] in TENANT_PARENTS:
            return "/".join(parts[:3])
        return None

    @classmethod
    def _in_tenant(cls, path: str) -> bool:
        return cls._tenant_of(path) is not None

    @classmethod
    def _tenants(cls, changed: Sequence[str] | None) -> list[str]:
        found = {cls._tenant_of(path) for path in changed or ()}
        return sorted(tenant for tenant in found if tenant)

    def _full_steps(self) -> list[tuple[str, list[str]]]:
        floors = [
            (
                f"{layer} layer 100% floor",
                [*UV, "coverage", "report", f"--include=src/vibey/{layer}/*", "--fail-under=100"],
            )
            for layer in LAYERS
        ]
        return [
            ("import-linter onion contract", [*UV, "lint-imports"]),
            ("mypy --strict src/vibey", [*UV, "mypy", "--strict", "src/vibey"]),
            (
                "mypy --strict on the other declared trees",
                [*UV, "python", "scripts/static_gates.py"],
            ),
            (
                "the whole suite with branch coverage",
                [
                    *UV,
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    "--cov=vibey",
                    "--cov-branch",
                    "--cov-report=",
                ],
            ),
            *floors,
            ("bandit", [*UV, "bandit", "-q", "-r", "src/vibey"]),
            ("pip-audit", [*UV, "pip-audit", "--skip-editable"]),
        ]

    @staticmethod
    def _is_vibey_python(path: str) -> bool:
        return path.startswith("src/vibey/") and path.endswith(".py")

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
        if self._forced():
            print(f"pre-push: {FORCE_ENV} is set: the full tier (tests, floors, bandit, pip-audit)")
            base, selection = None, None
            plan = self._full_steps()
        else:
            base, why = self.base()
            selection = self.select(base) if base else None
            print(self._announce(base, why, selection))
            plan = self.steps(base, selection)
        for name, argv in plan:
            started = self._clock()
            print(f"pre-push: {name}", flush=True)
            code = self._runner.run(argv).returncode
            took = self._clock() - started
            if code:
                print(f"pre-push: {name} FAILED (exit {code}, {took:.1f}s)", file=sys.stderr)
                if not self._forced():
                    print(
                        f"pre-push: {FORCE_ENV}=1 forces the full tier; `git push --no-verify` skips this hook (CI still gates)",
                        file=sys.stderr,
                    )
                return code if code > 0 else 1
        print(f"pre-push: ok ({self._clock() - began:.1f}s)")
        return 0

    def _announce(self, base: str | None, why: str, selection: Mapping[str, object] | None) -> str:
        if base is None:
            return f"pre-push T1: {why}; running the full tier"
        if selection is None:
            return (
                f"pre-push T1 against {base}: the selection could not be read; the full suite runs"
            )
        if selection.get("full"):
            reasons = selection.get("reasons")
            first = str(reasons[0]) if isinstance(reasons, list) and reasons else "a doubt"
            hint = ""
            if not (self._root / MAP_PATH).is_file():
                hint = f"\n  no affected-tests map: build one so later pushes run only what they affect:\n    {BUILD_COMMAND}"
            return f"pre-push T1 against {base}: FULL suite ({first}){hint}"
        targets = selection.get("targets")
        count = len(targets) if isinstance(targets, list) else 0
        return f"pre-push T1 against {base}: {count} affected test files"


# A bare function because it is this script's `__main__` entry point (ADR-0016).
def main() -> int:
    return PrePushTier().run()


if __name__ == "__main__":
    sys.exit(main())
