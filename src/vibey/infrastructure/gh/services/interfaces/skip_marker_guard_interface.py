# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.contracts.commit_message import CommitMessage
    from vibey.infrastructure.gh.models.skip_marker_finding import SkipMarkerFinding


@runtime_checkable
class SkipMarkerGuardInterface(Protocol):
    """Finds GitHub skip markers on their way into a permanent branch.

    A marker in a commit message, or in the title and body a squash merge turns into one,
    makes GitHub run no push workflow for the commit that carries it. On the release
    branch that is a release with no CI, no publish and no tag, and nothing red anywhere.
    """

    def markers_in(self, text: str) -> tuple[str, ...]:
        """Every marker `text` carries, lower-cased, each once, in the order found."""
        ...

    def commits(self, revisions: str, cwd: Path | None = ...) -> tuple[CommitMessage, ...]:
        """Every commit in the git revision range `revisions`, oldest first."""
        ...

    def findings(
        self,
        *,
        title: str,
        body: str,
        commits: Sequence[CommitMessage],
        exempt_authors: Sequence[str],
        exemptions_apply: bool,
    ) -> tuple[SkipMarkerFinding, ...]:
        """Every place a marker was found. A commit by an exempt author is skipped only
        while `exemptions_apply`; the title and body are never exempt."""
        ...
