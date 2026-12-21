# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresGateNoticeStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.gate_notice_interface import GateNoticeInterface


@runtime_checkable
class PostgresGateNoticeStoreInterface(Protocol):
    async def record(self, notice: GateNoticeInterface) -> bool: ...

    async def recorded(self, project_id: UUID) -> Mapping[UUID, frozenset[int]]: ...
