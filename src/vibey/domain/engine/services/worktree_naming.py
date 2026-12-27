# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.services.interfaces.worktree_naming_interface import (
    WorktreeNamingInterface,
)
from vibey.domain.engine.services.worktree import Worktree


@dataclass(frozen=True, slots=True)
class WorktreeNaming(WorktreeNamingInterface):
    """One project's BUILD worktree and branch names for one cycle."""

    project_id: UUID
    cycle: int
    namespace: str = Worktree.DEFAULT_BRANCH_NAMESPACE

    def __post_init__(self) -> None:
        if isinstance(self.cycle, bool) or not isinstance(self.cycle, int) or self.cycle < 1:
            raise ValueError(f"invalid cycle {self.cycle!r}: must be a whole number from 1")
        if not Worktree._NAMESPACE_RE.match(self.namespace):
            raise ValueError(
                f"invalid branch namespace {self.namespace!r}: must be 1-32 chars, "
                "lowercase alphanumeric and hyphens, starting with alphanumeric"
            )

    @property
    def scope(self) -> str:
        return self.project_id.hex[: Worktree.SCOPE_LENGTH]

    @property
    def managed_root(self) -> str:
        return f"{Worktree.WORKTREE_ROOT}/{self.scope}/{self.cycle}"

    @property
    def integration_branch(self) -> str:
        return self.branch(Worktree.INTEGRATION_ITEM_ID)

    def worktree_subpath(self, item_id: str) -> str:
        Worktree.validate_item_id(item_id)
        return f"{self.managed_root}/{item_id}"

    def branch(self, item_id: str) -> str:
        Worktree.validate_item_id(item_id)
        return f"{self.namespace}/{self.scope}/{self.cycle}/{item_id}"

    def legacy_branch(self, item_id: str) -> str:
        Worktree.validate_item_id(item_id)
        return f"{self.namespace}/{self.cycle}/{item_id}"

    def resolve_base(self, ref: str) -> str:
        # A job enqueued before names carried the project recorded its base as the
        # cycle-keyed integration branch. That name is shared by every project in the
        # repository, so it is read as this project's own integration branch -- never
        # looked up as written.
        if ref == self.legacy_branch(Worktree.INTEGRATION_ITEM_ID):
            return self.integration_branch
        return ref

    def is_managed(self, ref: str) -> bool:
        return ref.startswith(f"{self.namespace}/")
