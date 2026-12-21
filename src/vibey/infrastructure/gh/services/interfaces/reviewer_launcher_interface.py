# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Declares the unattended approver's trigger (sub-doctrine 12.f, ADR-0049). Declares only."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ReviewerLauncherInterface(Protocol):
    """Starts one independent reviewer for one pull request at one head."""

    def launch(self, number: int, head: str, marker: str) -> tuple[int, str]:
        """Run the reviewer, which must put `marker` in the body of any approval it submits;
        its exit status and the text it printed. Never raises: a reviewer
        that could not start is a non-zero status and a sentence, never an approval."""
        ...
