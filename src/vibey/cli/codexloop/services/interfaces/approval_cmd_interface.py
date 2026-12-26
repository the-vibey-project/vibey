# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ApprovalCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ApprovalCmdInterface(Protocol):
    @staticmethod
    def approval_cmd(ctx: Any, policy: str = ..., run_id: str | None = ...) -> None:
        """Queue an approval-policy change for the next control boundary."""
        ...
