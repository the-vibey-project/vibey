# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.heartbeat_plan import HeartbeatPlan


@runtime_checkable
class HeartbeatTimerInterface(Protocol):
    """Renders, installs, reports on and removes the heartbeat timer the tree declares."""

    def clone_dir(self) -> tuple[Path | None, str]:
        """(the repository the heartbeat is pushed from, problem)."""
        ...

    def interval_minutes(self) -> tuple[int, str]:
        """(minutes between beats, problem): at least one, at most half the trust window."""
        ...

    def render(self, python: str | None = ...) -> tuple[HeartbeatPlan | None, str]:
        """The plan, or `(None, problem)`. Refuses an interpreter, a `vibey_gh`, a log or a
        clone under a temporary directory or inside a git work tree, naming the key that
        moves it. `python` overrides the declared or running interpreter."""
        ...

    def install(self, plan: HeartbeatPlan, *, load: bool) -> tuple[list[str], bool]:
        """Create or repair the clone and write its gate; refuse unless that gate lets a
        synthetic heartbeat through; then write the units and, with `load`, (re)load them.
        One line per act, and whether everything asked for happened."""
        ...

    def next_steps(self, plan: HeartbeatPlan) -> list[str]:
        """The exact commands that load what `install` wrote, in order."""
        ...

    def status(self) -> tuple[list[str], bool]:
        """Installed and current, the clone and its gate's answer to a synthetic heartbeat,
        loaded (and lingering, under systemd), and the last beat's age and result; healthy
        only when all hold and the last beat was published inside the trust window."""
        ...

    def uninstall(self, *, apply: bool) -> list[str]:
        """Unload the timer and move its units and its clone aside; without `apply`, only say
        so."""
        ...
