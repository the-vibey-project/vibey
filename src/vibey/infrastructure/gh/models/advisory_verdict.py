# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.advisory import Advisory
from vibey.infrastructure.gh.models.advisory_exception import AdvisoryException


@dataclass(frozen=True)
class AdvisoryVerdict:
    """What one workspace's audit came to.

    `blocking` holds every advisory at the audit level or worse with no exception in force;
    `excepted` every one an exception covers, with that exception; `expired` exceptions
    past their date; `stale` exceptions that matched nothing at the audit level; and
    `unexplained` every package the report puts at the level or worse with no advisory
    at that level behind it -- a report this gate cannot account for is refused, not
    passed. `covered` names packages at the level only through excepted advisories, so
    the output says why they are not blocking.
    """

    workspace: str
    blocking: tuple[Advisory, ...]
    excepted: tuple[tuple[Advisory, AdvisoryException], ...]
    expired: tuple[AdvisoryException, ...]
    stale: tuple[AdvisoryException, ...]
    unexplained: tuple[str, ...]
    covered: tuple[str, ...]

    @property
    def ok(self) -> bool:
        """Nothing blocking, expired, stale or unexplained."""
        return not (self.blocking or self.expired or self.stale or self.unexplained)
