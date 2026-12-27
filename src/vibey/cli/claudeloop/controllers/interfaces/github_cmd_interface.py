# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GithubCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GithubCmdInterface(Protocol):
    @staticmethod
    def add(repo_ref: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def import_issue(issue_ref: str = ..., run_id: str | None = ...) -> None: ...
