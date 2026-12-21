# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BranchSyncConfig:
    """Keeping open topic branches current with the integration branch.

    A branch that sits behind eventually conflicts, and the longer it waits the worse the
    conflict — so syncing on every merge stops that accumulating. A contributor's branch
    is updated the way GitHub's own "Update branch" button does it, as a merge and never a
    rewrite, so nobody's history is rearranged underneath them.
    """

    enabled: bool = True
    update_contributor_branches: bool = True
    max_self_heals: int = 2

    def __post_init__(self) -> None:
        if not 0 <= self.max_self_heals <= 10:
            raise ValueError("branch_sync.max_self_heals must be between 0 and 10")
