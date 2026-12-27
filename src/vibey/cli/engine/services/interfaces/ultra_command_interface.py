# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `UltraCommand` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.ultra_status import UltraStatus


@runtime_checkable
class UltraCommandInterface(Protocol):
    async def status(self, project_id: UUID | None, *, as_json: bool, toml: Path) -> None: ...

    async def start(self, project_id: UUID | None, *, by: str | None) -> None: ...

    async def stop(self, project_id: UUID | None, *, by: str | None) -> None: ...

    async def no_cap(self, project_id: UUID | None, *, by: str | None, toml: Path) -> None: ...

    async def keep_cap(self, project_id: UUID | None, *, by: str | None, toml: Path) -> None: ...

    @staticmethod
    def rate(status: UltraStatus) -> str: ...

    def first_warning(self, status: UltraStatus) -> list[str]: ...

    @staticmethod
    def second_warning() -> list[str]: ...

    def render(
        self, status: UltraStatus, *, as_json: bool, ignored_declaration: Path | None = None
    ) -> str: ...

    @classmethod
    def ultra(cls) -> UltraCommandInterface: ...

    @staticmethod
    def ultra_start(project_id: Any = ..., by: Any = ...) -> None:
        """Start ULTRA: every BUILD pass runs with no turn limit, pass after pass."""
        ...

    @staticmethod
    def ultra_stop(project_id: Any = ..., by: Any = ...) -> None:
        """Stop ULTRA: no further pass starts. One action, binding at the next pass."""
        ...

    @staticmethod
    def ultra_status(project_id: Any = ..., as_json: bool = ..., toml: Any = ...) -> None:
        """Show the run: running or stopped, passes, cap, spend and measured cost."""
        ...
