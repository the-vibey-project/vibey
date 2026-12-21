# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.services.interfaces.ultra_pass_interface import UltraPassInterface
from vibey.domain.engine.services.job import Job


@dataclass(frozen=True, slots=True)
class UltraPass(UltraPassInterface):
    """One improvement pass of one work item. Passes are numbered from 1."""

    work_item_id: str
    number: int = 1

    def __post_init__(self) -> None:
        if self.number < 1:
            raise ValueError("an ULTRA pass is numbered from 1")

    def next(self) -> "UltraPass":
        return UltraPass(self.work_item_id, self.number + 1)

    def job_key(self, project_id: UUID, cycle: int) -> str:
        """The pass's idempotency key: one job per (project, cycle, item, pass)."""
        return Job.idempotency_key(
            project_id, cycle, "build.implement", f"ultra:{self.work_item_id}:{self.number}"
        )
