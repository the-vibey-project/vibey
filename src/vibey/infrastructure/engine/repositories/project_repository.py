# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import logging
from typing import Final

from vibey.infrastructure.engine.models.project_row_mapper import ProjectRowMapper
from vibey.infrastructure.engine.repositories.interfaces.project_repository_interface import (
    ProjectRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.phase_transitioned_draft_builder import (
    PhaseTransitionedDraftBuilder,
)


class ProjectRepository(ProjectRepositoryInterface):
    """Postgres persistence for project lifecycle and guarded phase updates."""

    logger = logging.getLogger(__name__)

    LIVE_CHECKOUT_INDEX: Final = "project_repo_live_uniq"

    """The partial unique index (migration 0021) that lets one live project hold a checkout.
Its name is how a refused insert is told apart from any other unique violation."""

    @classmethod
    @functools.cache
    def project_rows(cls) -> ProjectRowMapper:
        return ProjectRowMapper()

    """The one row mapper every reader of `project` shares. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def default_transition_drafts(cls) -> PhaseTransitionedDraftBuilder:
        return PhaseTransitionedDraftBuilder()
