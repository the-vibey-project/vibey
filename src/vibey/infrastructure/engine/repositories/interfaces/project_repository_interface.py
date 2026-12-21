# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ProjectRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.project_row_mapper import ProjectRowMapper
    from vibey.infrastructure.engine.repositories.interfaces.phase_transitioned_draft_builder_interface import (
        PhaseTransitionedDraftBuilderInterface,
    )


@runtime_checkable
class ProjectRepositoryInterface(Protocol):
    @classmethod
    def project_rows(cls) -> ProjectRowMapper: ...

    @classmethod
    def default_transition_drafts(cls) -> PhaseTransitionedDraftBuilderInterface: ...
