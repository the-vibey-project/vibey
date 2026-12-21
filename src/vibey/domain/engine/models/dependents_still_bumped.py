# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.reorder_refused import ReorderRefused


class DependentsStillBumped(ReorderRefused):
    """An un-bump of a job that bumped jobs still need. Un-bumping it would leave them
    holding a place they cannot use; un-bump them first."""

    def __init__(self, job_id: object, dependents: tuple[object, ...]) -> None:
        self.job_id = job_id
        self.dependents = dependents
        listed = ", ".join(str(dependent) for dependent in dependents)
        super().__init__(f"job {job_id} is needed by bumped jobs; un-bump them first: {listed}")
