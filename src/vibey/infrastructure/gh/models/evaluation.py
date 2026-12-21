# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Evaluation:
    subject: int
    comment_id: str
    author: str
    trusted: bool
    is_pull_request: bool
    state: str
    reason: str
    request: str = ""
    interaction: int = 0
    may_change_files: bool = False
    # Set when the comment addressed a legacy handle, so the workflow can say so out loud.
    warning: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)
