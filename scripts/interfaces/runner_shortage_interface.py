# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contracts `scripts/runner_shortage.py` implements. Interfaces declare; they never consume."""

from datetime import datetime
from typing import Any, Protocol


class ShortageForgeInterface(Protocol):
    """The part of the forge's Actions API the rescue reads and the one thing it changes."""

    def runs(self, branch: str, since: datetime) -> list[dict[str, Any]]:
        """Every workflow run on `branch` created at or after `since`."""
        ...

    def jobs(self, run_id: int) -> list[dict[str, Any]]:
        """The jobs of the run's latest attempt."""
        ...

    def annotations(self, job_id: int) -> list[str]:
        """The messages the forge attached to one job."""
        ...

    def rerun_failed(self, run_id: int) -> bool:
        """Re-run the run's failed jobs. False when the forge refused."""
        ...


class RunnerShortageInterface(Protocol):
    """Re-runs a CI run that is red only because no runner was ever assigned."""

    def rescue(self, now: datetime) -> list[dict[str, Any]]:
        """One finding per newest run of each branch and event: what was seen, what was done."""
        ...
