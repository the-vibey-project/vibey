# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WorkflowDialects` offers: the signatures of its public methods."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.models.workflow_dialect import WorkflowDialect


@runtime_checkable
class WorkflowDialectsInterface(Protocol):
    def select(self, cfg: GhConfig) -> WorkflowDialect:
        """The dialect of the forge `cfg` declares."""
        ...

    def others(self, dialect: WorkflowDialect) -> Sequence[WorkflowDialect]:
        """Every dialect whose workflow directory is not `dialect`'s."""
        ...

    def installs(self, dialect: WorkflowDialect, template: str) -> bool:
        """Whether `template` may be installed on `dialect`'s forge."""
        ...

    def waiver(self, dialect: WorkflowDialect, template: str) -> str:
        """Why `template` is not installed on `dialect`'s forge."""
        ...
