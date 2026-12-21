# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ImportedIssue` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ImportedIssueInterface(Protocol):
    def as_prompt_fragment(self) -> str: ...

    @staticmethod
    def parse_issue_ref(ref: str) -> tuple[str, str, int]:
        """Parse OWNER/REPO#N."""
        ...

    @staticmethod
    def parse_repo_ref(ref: str) -> tuple[str, str, str | None]:
        """Parse OWNER/REPO or OWNER/REPO@REF."""
        ...

    @staticmethod
    def import_github_issue(ref: str) -> ImportedIssueInterface: ...

    @staticmethod
    def materialize_issue_attachment(
        issue: ImportedIssueInterface, attachments_dir: Path
    ) -> Path: ...
