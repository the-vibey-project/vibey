# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.decision_interface import DecisionInterface


@dataclass(frozen=True)
class Decision(DecisionInterface):
    number: int
    branch: str
    action: str
    reason: str
    delete_branch: bool = False
    notify: bool = False
    # A fork is never written to locally; only GitHub's own endpoint may move it forward.
    fork: bool = False

    def describe(self) -> str:
        suffix = " and deleted its branch" if self.delete_branch else ""
        return f"#{self.number} ({self.branch}): {self.action}{suffix} — {self.reason}"
