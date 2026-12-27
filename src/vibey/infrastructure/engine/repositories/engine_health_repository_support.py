# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.infrastructure.engine.models.engine_health_row_mapper import EngineHealthRowMapper
from vibey.infrastructure.engine.repositories.interfaces.engine_health_repository_support_interface import (
    EngineHealthRepositorySupportInterface,
)


class EngineHealthRepositorySupport(EngineHealthRepositorySupportInterface):
    """The module-level members that lived in `vibey.infrastructure.engine.repositories.engine_health_repository_support`."""

    @classmethod
    @functools.cache
    def health_rows(cls) -> EngineHealthRowMapper:
        return EngineHealthRowMapper()

    """The one row mapper every reader of `engine_health` shares. Stateless."""
