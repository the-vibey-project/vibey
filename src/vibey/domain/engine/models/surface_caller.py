# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class SurfaceCaller:
    """Who is calling: the process and, when it works for a project, that project and job."""

    process: str
    project_id: UUID | None = None
    job_id: UUID | None = None

    def __post_init__(self) -> None:
        if not self.process:
            raise ValueError("process must not be empty")
        if self.job_id is not None and self.project_id is None:
            raise ValueError("job_id needs a project_id: the ledger is project-scoped")
