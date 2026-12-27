# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class YankConfig:
    """Report which releases an index holds below the one just published.

    Named `yank` because that is what a human does with the list. **Nothing here yanks
    anything: PyPI provides no way to.** The legacy upload endpoint answers `405 Method Not
    Allowed` for `:action=yank`, the `/manage/...` route the web UI uses is CSRF-protected
    against non-browser callers, and programmatic access is an open upstream request
    (pypa/packaging-problems#633, pypi/warehouse#12708). No token changes that. See
    vibey_gh/yank.py.

    That is arguably correct. PEP 592 defines a yanked release as one with "a serious
    problem which should prevent it from being installed" — a distress signal, not a
    tidiness marker. Installers still resolve a yanked version when a pin demands one, so
    nothing is reclaimed; what changes is that everyone pinned to it starts seeing a warning
    about a release that may be fine. The manual click keeps that deliberate.

    Off by default on both indexes and separately switchable, because even the report is
    noise for a repository that does not want it. The version just published is never
    listed, whatever these are set to.
    """

    pypi: bool = False
    testpypi: bool = False
    # How many releases below the newest to leave alone, so a rollback target survives.
    # 0 reports everything superseded.
    keep: int = 0
    # Article V.4 of the Constitution: a RATIFIED change to any of these files supersedes
    # every previous release, zero exceptions — `keep` and the per-index switches above are
    # overridden for that release. fnmatch globs, repository-relative.
    governance_paths: tuple[str, ...] = (
        "docs/constitution.md",
        "docs/commandments.md",
        "docs/bill-of-rights.md",
        "docs/sd-*.md",
    )

    def __post_init__(self) -> None:
        if self.keep < 0:
            raise ValueError("yank.keep must not be negative")
