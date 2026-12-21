# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The authoring hook: after an edit of a file under src/vibey/, show what of it no test covers.

The 100% branch floor is checked where the code is written (docs/plans/test-tiers.md). This is the
Claude Code `PostToolUse` form: it reads the hook event on stdin, and when the edit was of a source
file the root suite measures, runs

    vibey-gh cover-changed --files <that file>

which runs only the tests mapped to it, with branch coverage, and prints the uncovered lines and
branches of its changed lines. The answer goes back to the model as extra context: it is never a
block, and an edit that is covered, or not checkable, says nothing at all.

It is fast or it is silent about why: the run is cut off after `TIMEOUT` seconds (a stale or
missing affected-tests map selects the whole suite, which is not an editing-time cost), and with no
map it does not start one, it names the one command that builds it.

Cursor, Codex and Antigravity have no such hook. They run the same command by hand, as a step after
editing a source file; the pre-push hook and the `gates` job run it for them (docs/guides, the
vibey-testing skill). The files outside src/vibey/ are outside this suite's coverage
configuration: scripts/, plugins/ and the rest of the repository root are checked by their own gates.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

try:
    from scripts.interfaces.cover_hook_interface import (
        CoverHookInterface,
        HookResult,
        HookRunnerInterface,
    )
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.cover_hook_interface import (  # type: ignore[import-not-found,no-redef]
        CoverHookInterface,
        HookResult,
        HookRunnerInterface,
    )

REPO = Path(__file__).resolve().parents[1]
SOURCE_ROOT = "src/vibey/"
MAP_PATH = ".vibey/test-impact.json"
BUILD_COMMAND = "uv run --extra dev vibey-gh test-impact build"
TIMEOUT = 90.0
EDIT_TOOLS = ("Edit", "Write", "MultiEdit")


class SubprocessHookRunner(HookRunnerInterface):
    """Runs a command in its own process group so a timeout takes its pytest workers with it."""

    def __init__(self, cwd: Path = REPO) -> None:
        self._cwd = cwd

    def run(self, argv: Sequence[str], *, timeout: float) -> HookResult:
        process = subprocess.Popen(
            list(argv),
            cwd=self._cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return HookResult(-1, "", timed_out=True)
        return HookResult(process.returncode, output or "")


class CoverHook(CoverHookInterface):
    """Implements `CoverHookInterface`."""

    def __init__(
        self,
        *,
        root: Path = REPO,
        runner: HookRunnerInterface | None = None,
        timeout: float = TIMEOUT,
    ) -> None:
        self._root = root
        self._runner = runner or SubprocessHookRunner(root)
        self._timeout = timeout

    def target(self, event: Mapping[str, object]) -> str | None:
        if event.get("tool_name") not in EDIT_TOOLS:
            return None
        tool_input = event.get("tool_input")
        raw = tool_input.get("file_path") if isinstance(tool_input, dict) else None
        if not isinstance(raw, str) or not raw:
            return None
        path = Path(raw)
        try:
            relative = (
                (path if path.is_absolute() else self._root / path)
                .resolve()
                .relative_to(self._root.resolve())
            )
        except ValueError:
            return None
        name = relative.name
        tested = name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"
        text = relative.as_posix()
        return (
            text if text.startswith(SOURCE_ROOT) and name.endswith(".py") and not tested else None
        )

    def run(self, event: Mapping[str, object]) -> str:
        path = self.target(event)
        if path is None:
            return ""
        if not (self._root / MAP_PATH).is_file():
            return (
                f"cover-changed skipped for {path}: no affected-tests map, so it would run the "
                f"whole suite. Build the map once and every edit is checked in seconds: {BUILD_COMMAND}"
            )
        done = self._runner.run(
            ["uv", "run", "--extra", "dev", "vibey-gh", "cover-changed", "--files", path],
            timeout=self._timeout,
        )
        if done.timed_out:
            return (
                f"cover-changed for {path} did not finish in {self._timeout:.0f}s and was stopped "
                f"(a stale map selects the whole suite). Run it by hand: "
                f"uv run --extra dev vibey-gh cover-changed --files {path}"
            )
        if done.returncode == 0:
            return ""
        verdict = (
            "leaves lines or branches nothing covers"
            if done.returncode == 1
            else "could not be checked"
        )
        return f"cover-changed: your edit of {path} {verdict}:\n{done.output.strip()}\nWrite the test that covers them."


# A bare function because it is this script's `__main__` entry point (ADR-0016).
def main() -> int:
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    message = CoverHook().run(event if isinstance(event, dict) else {})
    if message:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "additionalContext": message,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
