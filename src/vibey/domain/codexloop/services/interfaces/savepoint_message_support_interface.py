# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SavepointMessageSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SavepointMessageSupportInterface(Protocol):
    @staticmethod
    def format_savepoint_commit_message(
        *,
        run_id: str,
        attempt: int,
        verdict_name: str,
        summary: str,
        remaining_work: tuple[str, ...] = ...,
        changed_paths: tuple[str, ...] = ...,
        label: str = ...,
    ) -> tuple[str, str]:
        """Return (subject, body) using Conventional Commits."""
        ...
