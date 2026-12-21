# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class DependencyCannotFinish(ReorderRefused):
    """A job depends on one that can never succeed -- failed, cancelled, or in a state
    this vibey does not know -- so bumping it would claim a place it can never use."""

    def __init__(self, job_id: object, blockers: tuple[tuple[object, str], ...]) -> None:
        self.job_id = job_id
        self.blockers = blockers
        listed = ", ".join(f"{blocker} ({state})" for blocker, state in blockers)
        super().__init__(f"job {job_id} depends on jobs that can never finish: {listed}")
