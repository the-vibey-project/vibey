# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `vibey config refresh` found, and what it wrote."""

from dataclasses import dataclass

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.config_table_change import ConfigTableChange


@dataclass(frozen=True, slots=True)
class ConfigRefreshReport:
    project: ProjectRecord
    changes: tuple[ConfigTableChange, ...]
    blockers: tuple[str, ...]
    unfinished_jobs: int
    open_gates: int
    replan: bool
    written: bool = False
    spent_dollars: float = 0.0
    cap_dollars: float | None = None
