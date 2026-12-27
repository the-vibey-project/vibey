# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ApproverRunInterface(Protocol):
    """Looks at every open pull request and wakes the delegated approver for the eligible."""

    def run(self, dry_run: bool = ...) -> int:
        """One pass. Each open pull request is judged by `approval_check` first, and only a
        granted one is handed to a reviewer; a refusal costs nothing. With `dry_run` nothing
        is launched. Returns 0 when the pass completed, 1 when a reviewer or a read failed."""
        ...
