# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING

from vibey.domain.engine.services.branch_ownership import BranchOwnership
from vibey.domain.engine.services.interfaces.branch_ownership_interface import (
    BranchOwnershipInterface,
)
from vibey.domain.engine.services.interfaces.worktree_interface import WorktreeInterface

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.domain.engine.services.worktree_naming import WorktreeNaming


class Worktree(WorktreeInterface):
    """Pure naming rules for BUILD work-item worktrees (M6 task 6.2), scoped per project.

    No I/O here -- just the deterministic path/branch scheme the infrastructure worktree
    manager uses, kept pure so the manager, the integration branch, the status document and
    the delivery bridge never disagree about where a work item's worktree lives or what its
    branch is called. Returns relative path strings rather than `pathlib.Path`: domain/
    forbids pathlib (test_domain_purity.py), so joining onto a repo root is infrastructure's
    job.

    **Names carry the project, not only the cycle.** They used to be
    `.vibey/worktrees/<cycle>/<item>` on branch `vibey/<cycle>/<item>`, and every project in
    one repository shares that repository's refs -- including every delivery the triaged
    bridge runs in a linked worktree of the main checkout. A delivery in cycle 1 therefore
    found an unrelated August project's `vibey/1/ws` and `vibey/1/integration`, built on that
    history, and would have published it. The scheme is now
    `.vibey/worktrees/<scope>/<cycle>/<item>` on `<namespace>/<scope>/<cycle>/<item>`, where
    `scope` is the first eight hex digits of the project id. Eight digits make a collision
    unlikely, not impossible, so the name is not the only defence: every branch BUILD creates
    also records the full project id and its base commit (`BranchOwnership`), and a branch
    whose record does not name this project is refused, never adopted.
    """

    _ITEM_ID_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,63}$")

    _NAMESPACE_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,31}$")

    DEFAULT_BRANCH_NAMESPACE = "vibey"

    """The first segment of every BUILD branch name."""

    WORKTREE_ROOT = ".vibey/worktrees"

    """Where BUILD worktrees live, relative to the project's repository."""

    INTEGRATION_ITEM_ID = "integration"

    """The reserved item id of the branch `build.integrate` merges items into."""

    SCOPE_LENGTH = 8

    """How many leading hex digits of the project id name it in paths and branches -- the same
short id the delivery bridge puts in its pull-request branch (`delivery/<issue>-<id8>`)."""

    @staticmethod
    def validate_item_id(item_id: str) -> None:
        if not Worktree._ITEM_ID_RE.match(item_id):
            raise ValueError(
                f"invalid work item id {item_id!r}: must be 1-64 chars, "
                "lowercase alphanumeric and hyphens, starting with alphanumeric"
            )

    @classmethod
    @functools.cache
    def _naming_seam(cls) -> Callable[..., WorktreeNaming]:
        from vibey.domain.engine.services.worktree_naming import WorktreeNaming

        return WorktreeNaming

    _OWNERSHIP_SEAM: type[BranchOwnershipInterface] = BranchOwnership
