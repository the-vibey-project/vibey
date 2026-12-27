# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.services.interfaces.branch_ownership_interface import (
    BranchOwnershipInterface,
)


@dataclass(frozen=True, slots=True)
class BranchOwnership(BranchOwnershipInterface):
    """What the repository records about who created a BUILD branch, and from where.

    Recorded before the branch exists, so a create killed half-way leaves a branch that
    still proves whose it is; read back before a branch is reused, based on, or merged.
    Values are kept as written: a malformed record is a foreign one, not an error."""

    branch: str
    project_id: str | None
    base: str | None

    def verify(self, project_id: UUID) -> str:
        if self.project_id is None:
            raise ForeignBranchRefused(self.branch, project_id, "it records no creating project")
        if self.project_id != str(project_id):
            raise ForeignBranchRefused(
                self.branch, project_id, f"it records project {self.project_id} as its creator"
            )
        if not self.base:
            raise ForeignBranchRefused(self.branch, project_id, "it records no base commit")
        return self.base
