# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Re-run CI on a permanent branch when it is red only because no runner was ever assigned.

    python scripts/runner_shortage.py OUT_FILE

GitHub gives up on a job no hosted runner picks up, and reports it `cancelled`. On 2026-12-28
and 29 that happened to the macOS jobs for hours at a time: `main` and `develop` were red with
no test failing, and each run went green only after somebody re-ran it, several times over.

Declared in `scripts/daily_lanes.toml` `[runner_shortage]`. A run is re-run, failed jobs only,
when every red job is one of these and at least one is the first:

* **unassigned** -- cancelled, never given a runner, and the forge's own annotation says so;
* **a consequence** -- it failed only at a declared step that reports on other jobs.

Any other red job is a real failure: the run is left alone, because re-running it would hide a
flake (ADR-0083 re-runs those once). The attempts are bounded, and only the newest run of a
branch and event is looked at. Nothing here merges, approves, releases or deletes (12.d).

OUT_FILE receives the ids of re-run runs that finished green recently, one per line, for
`vibey-gh branch-health`: a re-run started with the workflow's own token may not start the
workflow that closes the branch's red issue.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

try:
    from scripts.interfaces.runner_shortage_interface import (
        RunnerShortageInterface,
        ShortageForgeInterface,
    )
    from scripts.self_healer import CONFIG, REPO, GhRunForge
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.runner_shortage_interface import (  # type: ignore[import-not-found,no-redef]
        RunnerShortageInterface,
        ShortageForgeInterface,
    )
    from self_healer import (  # type: ignore[import-not-found,no-redef]
        CONFIG,
        REPO,
        GhRunForge,
    )

GREEN = {"success", "skipped", "neutral"}


class GhShortageForge(GhRunForge, ShortageForgeInterface):
    """The Actions API through `gh`. A failed read raises: an unread job is not a lost one."""

    def __init__(self, execute: Callable[..., Any] = subprocess.run) -> None:
        self._execute = execute

    def jobs(self, run_id: int) -> list[dict[str, Any]]:
        return self._lines(f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/jobs", ".jobs[]")

    def annotations(self, job_id: int) -> list[str]:
        found = self._lines(f"repos/{{owner}}/{{repo}}/check-runs/{job_id}/annotations", ".[]")
        return [str(note.get("message", "")) for note in found]

    def _lines(self, path: str, items: str) -> list[dict[str, Any]]:
        proc = self._execute(
            ["gh", "api", f"{path}?per_page=100", "--paginate", "--jq", f"{items} | @json"],
            capture_output=True,
            text=True,
            check=False,
        )
        proc.check_returncode()
        return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


class RunnerShortage(RunnerShortageInterface):
    """Judges the newest run of each watched branch and event, and re-runs the lost ones."""

    def __init__(self, forge: ShortageForgeInterface, settings: dict[str, Any]) -> None:
        self._forge = forge
        self._workflow = str(settings["workflow"])
        self._branches = [str(b) for b in settings["branches"]]
        self._events = {str(e) for e in settings["events"]}
        self._window = timedelta(hours=float(settings["window_hours"]))
        self._settled = timedelta(hours=float(settings["settled_hours"]))
        self._max_attempts = int(settings["max_attempts"])
        self._annotation = str(settings["annotation"])
        self._consequences = {str(s) for s in settings["consequence_steps"]}

    def rescue(self, now: datetime) -> list[dict[str, Any]]:
        return [
            self._judge(branch, run, now)
            for branch in self._branches
            for run in self._newest(branch, now)
        ]

    def _newest(self, branch: str, now: datetime) -> list[dict[str, Any]]:
        newest: dict[str, dict[str, Any]] = {}
        for run in self._forge.runs(branch, now - self._window):
            event = str(run.get("event"))
            if event not in self._events or Path(str(run.get("path", ""))).name != self._workflow:
                continue
            if event not in newest or str(run["created_at"]) > str(newest[event]["created_at"]):
                newest[event] = run
        return [newest[event] for event in sorted(newest)]

    def _judge(self, branch: str, run: dict[str, Any], now: datetime) -> dict[str, Any]:
        attempt = int(run.get("run_attempt", 1))
        finding = {
            "branch": branch,
            "event": run["event"],
            "id": int(run["id"]),
            "attempt": attempt,
            "url": run.get("html_url", ""),
        }
        if run.get("status") != "completed":
            return {**finding, "action": "none", "why": "still running"}
        if run.get("conclusion") == "success":
            ended = datetime.fromisoformat(str(run["updated_at"]))
            recent = attempt > 1 and now - ended <= self._settled
            action = "settled" if recent and run["event"] == "push" else "none"
            return {**finding, "action": action, "why": "green"}
        lost: list[str] = []
        for job in self._forge.jobs(int(run["id"])):
            if job.get("conclusion") in GREEN or self._is_consequence(job):
                continue
            if not self._is_unassigned(job):
                return {**finding, "action": "none", "why": f"{job['name']} really failed"}
            lost.append(str(job["name"]))
        if not lost:
            return {**finding, "action": "none", "why": "no job was left without a runner"}
        why = f"no runner for {', '.join(sorted(lost))}"
        if attempt >= self._max_attempts:
            return {**finding, "action": "none", "why": f"{why}; attempt limit reached"}
        done = self._forge.rerun_failed(int(run["id"]))
        return {**finding, "action": "re-run" if done else "refused", "why": why}

    def _is_unassigned(self, job: dict[str, Any]) -> bool:
        if job.get("conclusion") != "cancelled" or job.get("runner_name"):
            return False
        return any(self._annotation in note for note in self._forge.annotations(int(job["id"])))

    def _is_consequence(self, job: dict[str, Any]) -> bool:
        failed = {s.get("name") for s in job.get("steps") or [] if s.get("conclusion") == "failure"}
        return job.get("conclusion") == "failure" and bool(failed) and failed <= self._consequences


def table(findings: list[dict[str, Any]]) -> str:
    """The findings as Markdown for the step summary. Module-level, as `self_healer.table` is."""
    if not findings:
        return "### Runner shortage\n\nNo run of a watched branch in the window.\n"
    rows = "\n".join(
        f"| {f['branch']} | {f['event']} | [{f['attempt']}]({f['url']}) | {f['action']} | {f['why']} |"
        for f in findings
    )
    head = "| Branch | Event | Attempt | Action | Why |\n|---|---|---|---|---|\n"
    return f"### Runner shortage\n\n{head}{rows}\n"


def main(argv: list[str], forge: ShortageForgeInterface | None = None) -> int:
    """Entry point. Module-level as every script's is."""
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    settings = tomllib.loads((REPO / CONFIG).read_text(encoding="utf-8"))["runner_shortage"]
    findings = RunnerShortage(forge or GhShortageForge(), settings).rescue(datetime.now(UTC))
    settled = [f"{f['id']}\n" for f in findings if f["action"] == "settled"]
    Path(argv[0]).write_text("".join(settled), encoding="utf-8")
    print(table(findings))
    # A refused re-run is a rescue that did not happen, so the job says so in red.
    return 1 if any(f["action"] == "refused" for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
