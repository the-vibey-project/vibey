# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PrAutomationEvaluation:
    pr: int
    head_sha: str
    base: str
    author: str
    trusted: bool
    state: str
    pending_checks: tuple[str, ...] = ()
    failed_checks: tuple[str, ...] = ()
    repair_attempt: int = 0
    repair_branch: str | None = None
    reason: str = ""

    def to_json(self) -> str:
        payload = asdict(self)
        payload["pending_checks"] = list(self.pending_checks)
        payload["failed_checks"] = list(self.failed_checks)
        return json.dumps(payload, sort_keys=True)
