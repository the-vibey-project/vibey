# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GitHubReadsInterface(Protocol):
    """Reads of GitHub's own objects. The `CompletedProcess` verbs never raise on an exit
    status; the others raise `RuntimeError` for a refusal and `ValueError` for an answer
    that is not JSON."""

    @property
    def executable(self) -> str:
        """The `gh` this would run."""
        ...

    def own_repository(self) -> str:
        """`owner/name` of the repository in hand."""
        ...

    def repository(self, name: str) -> subprocess.CompletedProcess[str]:
        """A repository's settings."""
        ...

    def topics(self, name: str) -> subprocess.CompletedProcess[str]:
        """A repository's topics."""
        ...

    def setting(self, name: str, endpoint: str) -> subprocess.CompletedProcess[str]:
        """One on/off setting's endpoint."""
        ...

    def rulesets(self, path: str) -> subprocess.CompletedProcess[str]:
        """Every page of the ruleset listing at `path`."""
        ...

    def ruleset(self, name: str, ruleset_id: object) -> Any:
        """One ruleset with its rules and bypass actors."""
        ...

    def commit(self, name: str, ref: str) -> Any:
        """The commit `ref` names in a repository."""
        ...

    def advisory(self, advisory: str) -> Any:
        """One entry of the advisory database."""
        ...
