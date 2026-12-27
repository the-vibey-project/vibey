# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState


@dataclass(frozen=True, slots=True, kw_only=True)
class SurfaceOperationRecord:
    """The intent, and in time the result, of one guarded operation."""

    surface: str
    op_id: str
    operation: str
    request_digest: str
    state: SurfaceOperationState
    result: object
    detail: str
    request_id: str
    instance: str
    attempts: int
    created_at: datetime
    updated_at: datetime
