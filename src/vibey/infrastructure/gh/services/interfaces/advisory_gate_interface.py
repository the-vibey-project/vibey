# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.advisory_exception import AdvisoryException
    from vibey.infrastructure.gh.models.advisory_verdict import AdvisoryVerdict


@runtime_checkable
class AdvisoryGateInterface(Protocol):
    """Gates a change on the advisories `npm audit` reports, less the declared exceptions.

    `npm audit --audit-level=high` has one answer to an advisory with no patched release:
    fail every pull request until one is published. This keeps that answer for everything
    nobody has decided about, and lets a reviewed, expiring exception stand for the rest --
    printed on every run, and refused the moment it expires, stops matching, or a patched
    release makes it unnecessary.
    """

    def exceptions(self, path: Path) -> tuple[AdvisoryException, ...]:
        """Every exception declared in `path`, validated. A missing file declares none.

        Raises `ValueError` naming the entry and the key on anything malformed.
        """
        ...

    def audit(self, workspace: Path) -> Mapping[str, Any]:
        """`npm audit --json` run in `workspace`, decoded.

        Raises `RuntimeError` when npm reports an error or prints something that is not an
        audit report: an audit that could not be read is one that never ran. When the
        advisory service itself could not be reached, the error names that cause so
        `[advisories] on_unavailable` can decide whether it is a refusal or a warning.
        """
        ...

    def verdict(
        self,
        report: Mapping[str, Any],
        *,
        workspace: str,
        exceptions: Sequence[AdvisoryException],
        audit_level: str,
        today: date,
    ) -> AdvisoryVerdict:
        """Judge one workspace's audit report against the exceptions declared for it."""
        ...

    def patched_version(self, advisory: str, package: str) -> str | None:
        """The first patched release of `package` the advisory database names, or `None`
        when it names none. Raises `RuntimeError` when the database cannot be read."""
        ...

    def run(self, workspaces: Sequence[str], audit_file: Path | None = ...) -> int:
        """Audit each workspace, print every finding and every exception honoured, and
        return the exit status: 0 clean, 1 refused. With `on_unavailable = "warn"`, a
        workspace whose advisory service did not answer is a printed warning, not a refusal.
        """
        ...
