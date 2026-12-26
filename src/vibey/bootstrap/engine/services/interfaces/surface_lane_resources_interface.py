# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a surface lane needs from the application, and nothing else (ADR-0047)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.project_repository_interface import (
        ProjectRepositoryInterface,
    )
    from vibey.domain.engine.services.interfaces.measure_config_interface import (
        MeasureConfigInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
        PostgresLedgerRepositoryInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
        PostgresOrmInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_dead_letter_repository_interface import (
        PostgresSurfaceDeadLetterRepositoryInterface,
    )
    from vibey.infrastructure.engine.repositories.interfaces.postgres_surface_operation_repository_interface import (
        PostgresSurfaceOperationRepositoryInterface,
    )


@runtime_checkable
class SurfaceLaneResourcesInterface(Protocol):
    @property
    def ledger(self) -> PostgresLedgerRepositoryInterface: ...

    @property
    def projects(self) -> ProjectRepositoryInterface: ...

    @property
    def surface_operations(self) -> PostgresSurfaceOperationRepositoryInterface: ...

    @property
    def surface_dead_letters(self) -> PostgresSurfaceDeadLetterRepositoryInterface: ...

    @property
    def orm(self) -> PostgresOrmInterface: ...

    @property
    def measure(self) -> MeasureConfigInterface: ...
