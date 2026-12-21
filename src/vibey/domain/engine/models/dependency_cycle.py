# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class DependencyCycle(ReorderRefused):
    """Jobs depend on one another in a ring, so none of them can ever be claimed.

    Refused rather than broken arbitrarily: which job of a ring should run first is
    not a question an ordering rule can answer.
    """

    def __init__(self, job_ids: tuple[object, ...]) -> None:
        self.job_ids = job_ids
        listed = ", ".join(str(job_id) for job_id in job_ids)
        super().__init__(f"these jobs depend on one another in a ring: {listed}")
