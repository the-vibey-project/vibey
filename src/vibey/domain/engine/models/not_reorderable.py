# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class NotReorderable(ReorderRefused):
    """A job's place in the queue cannot be changed.

    Only a job that is still waiting, parked or running can be moved: a finished job
    will never be claimed again, and a job in a state or phase this vibey does not
    know is one it will not write (vibey#287).
    """

    def __init__(self, job_id: object, why: str) -> None:
        self.job_id = job_id
        self.why = why
        super().__init__(f"job {job_id} cannot be moved in the queue: {why}")
