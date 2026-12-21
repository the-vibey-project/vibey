# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.models.process_info import ProcessInfo


@dataclass(frozen=True, slots=True)
class StopPlan:
    """Every process `stop` would signal: the workers, then what they started."""

    workers: tuple[ProcessInfo, ...]
    descendants: tuple[ProcessInfo, ...]
    # Workers a project-scoped stop does NOT stop because they serve more than that project
    # (`--all-projects`) or an unnamed one (a bare worker serves the latest project). Any of
    # them may hold a lease on the project, so a recovery that resets leases must say so.
    left_running: tuple[ProcessInfo, ...] = ()

    @property
    def targets(self) -> tuple[ProcessInfo, ...]:
        return (*self.workers, *self.descendants)
