# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class ReorderConflict(ReorderRefused):
    """The database broke a lock cycle by aborting this request. Nothing moved; a
    retry is safe, because every reorder is idempotent under replay."""

    def __init__(self, job_id: object) -> None:
        self.job_id = job_id
        super().__init__(
            f"job {job_id} was not moved: another transaction held the same rows and the "
            "database aborted this request to break the deadlock; retry it"
        )
