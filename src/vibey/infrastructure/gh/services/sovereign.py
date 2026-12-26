# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import subprocess
from collections.abc import Callable

from vibey.infrastructure.gh.models.readiness import Readiness
from vibey.infrastructure.gh.services.interfaces.lane_readiness_interface import (
    LaneReadinessInterface,
)
from vibey.infrastructure.gh.services.interfaces.sovereign_interface import SovereignInterface


class Sovereign(SovereignInterface):
    """Sovereign readiness (doctrine 8.a): is the free path actually able to take this?

    Doctrine 8.a makes the 100% sovereign path the *preferred* way to run, not the
    fallback of last resort. Acting on that safely needs one fact a workflow cannot
    otherwise learn: whether a runner carrying the sovereign label is online **now**.

    Without that fact the compliant-looking change is a trap, and it is worth naming
    because it has already cost this project a production outage in another costume.
    `review-sovereign` runs on a self-hosted runner. Disabled, the job *skips*, and a
    skipped job counts as completed. Enabled with no runner online, it **queues** — not
    failed, not cancelled, simply pending. The job that publishes the required
    `PR evaluate / gate` and `PR review / gate` checks need it and the review gate is guarded by `always()`, which waits for
    needs to *complete*. So switching the sovereign lane on by default, with no probe,
    blocks every pull request permanently and silently, with no red check to point at.

    **The workflow cannot ask GitHub**: the runners API needs `administration: read`, which
    `GITHUB_TOKEN` cannot be granted at all. Depending on a privileged forge API to discover
    whether one's *own* machine is up would also invert 8.a — it makes the sovereign lane's
    availability contingent on a counterparty's capability, which is precisely what doctrine
    10.a warns about.

    So the machine says so itself, in the plainest artifact both sides already share: a
    git ref. A timer on the operator's machine calls `beat()`, which pushes an empty
    commit to a ref outside `refs/heads/` — no branch, nothing for doctrine 9.a's tidy
    pass to find. Any job with ordinary `contents: read` fetches that ref and reads its
    timestamp. Fresh means ready.

    **A heartbeat is a claim, so it is published only when it is true** (ADR-0060). The machine
    that publishes it CAN ask GitHub, with the runner's own credential, and does: `beat()` takes
    a `LaneReadinessInterface` and pushes nothing unless the runner is registered and online and
    the model endpoint answers. A read that fails is a refusal, never an assumed "up". Withheld,
    the heartbeat goes stale on its own and the gate falls back honestly. The old publisher said
    "up" whenever its supervisor had a live process, which included the thirty seconds of every
    failing restart cycle.

    **And it is only ever pushed through a gate.** `beat()` pushes from the repository it is
    given -- the timer's own clone (`vibey.infrastructure.gh.services.heartbeat_clone`) -- and withholds, saying why,
    when that repository or its pre-push gate is missing. A refused push is reported with the
    tail of what git said, credentials scrubbed, so the record carries its own evidence.

    The failure direction is deliberate throughout: anything unreadable, unparseable, or stale
    reports **not ready**. A missing heartbeat costs a sovereign review; a false positive costs
    every gate in the repository.
    """

    TIMED_OUT = 124

    _TIMEOUT_SECONDS = 60

    _URL_USERINFO = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s@]+@")

    _TOKEN = re.compile(r"\b(?:gh[opusr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b")

    _COLOUR = re.compile(r"\x1b\[[0-9;]*m")

    GitSeam = Callable[..., tuple[int, str]]

    @staticmethod
    def _run(
        *cmd: str,
        cwd: str | None = None,
        stderr: bool = False,
        process: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> tuple[int, str]:
        """(exit status, stripped standard output -- or, with `stderr`, standard error).

        The one place this module starts a process. `process` stands in for `subprocess.run`,
        and `beat` and `probe` take a `run` that stands in for this whole method. `stderr` is how a push is run:
        git says why it refused a push on standard error and nowhere else. A git that did not
        finish in time is `TIMED_OUT`; one that could not be started is 127.
        """
        try:
            proc = (process or subprocess.run)(
                cmd,
                capture_output=True,
                text=True,
                timeout=Sovereign._TIMEOUT_SECONDS,
                check=False,
                cwd=cwd,
            )
        except subprocess.TimeoutExpired:
            return Sovereign.TIMED_OUT, ""
        except OSError:
            return 127, ""
        return proc.returncode, (proc.stderr if stderr else proc.stdout).strip()

    @staticmethod
    def _git_over(run: GitSeam | None, cwd: str | None) -> GitSeam | None:
        """`run` as the heartbeat's git seam, or None for the heartbeat's own."""
        if run is None:
            return None
        return lambda *args, stderr=False: run("git", *args, cwd=cwd, stderr=stderr)

    @staticmethod
    def beat(
        ref: str,
        *,
        readiness: LaneReadinessInterface,
        remote: str = "origin",
        cwd: str | None = None,
        run: GitSeam | None = None,
    ) -> Readiness:
        """`SovereignHeartbeat(...).beat(readiness)`: publish only through the gate of the
        repository at `cwd`, and only when the lane can serve."""
        from vibey.infrastructure.gh.services.sovereign_heartbeat import SovereignHeartbeat

        git = Sovereign._git_over(run, cwd)
        return SovereignHeartbeat(ref, remote=remote, cwd=cwd, git=git).beat(readiness)

    @staticmethod
    def probe(
        ref: str,
        *,
        max_age_minutes: int,
        remote: str = "origin",
        cwd: str | None = None,
        now: float | None = None,
        run: GitSeam | None = None,
    ) -> Readiness:
        """`SovereignHeartbeat(...).probe(...)`: whether the lane may be scheduled now."""
        from vibey.infrastructure.gh.services.sovereign_heartbeat import SovereignHeartbeat

        git = Sovereign._git_over(run, cwd)
        return SovereignHeartbeat(ref, remote=remote, cwd=cwd, git=git).probe(
            max_age_minutes=max_age_minutes, now=now
        )
