# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True, slots=True)
class DeploymentControlRequest:
    """The one job a deploy plan, cancel or rollback request became."""

    job_id: UUID
    kind: str
    phase: Phase
    subject: str
