# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class IssueAutomationEvaluation:
    issue: int
    title: str
    author: str
    trusted: bool
    state: str
    fingerprint: str
    base: str
    branch: str
    attempt: int = 0
    pull_request: int | None = None
    labels: tuple[str, ...] = ()
    reason: str = ""

    @property
    def pr_title(self) -> str:
        """A pull-request title derived from untrusted text, made safe to pass as argv."""
        return f"fix: {self.title}" if self.title else f"fix: resolve issue #{self.issue}"

    def to_json(self) -> str:
        payload = asdict(self)
        payload["labels"] = list(self.labels)
        payload["pr_title"] = self.pr_title
        return json.dumps(payload, sort_keys=True)
