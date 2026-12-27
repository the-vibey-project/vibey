# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class UnknownJob(ReorderRefused):
    """No job with the given id exists in the project the request named."""

    def __init__(self, job_id: object) -> None:
        self.job_id = job_id
        super().__init__(f"unknown job {job_id}")
