# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresHandoffRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.handoff_envelope import HandoffEnvelope
    from vibey.domain.engine.models.gate_result import GateResult


@runtime_checkable
class PostgresHandoffRepositoryInterface(Protocol):
    @staticmethod
    def envelope_to_json(envelope: HandoffEnvelope) -> str: ...

    @staticmethod
    def violations_to_json(result: GateResult) -> str: ...

    async def record(self, envelope: HandoffEnvelope) -> UUID: ...

    async def get(self, handoff_id: UUID) -> Mapping[str, object] | None: ...

    async def list_for_pair(
        self, project_id: UUID, *, from_engine: str | None, to_engine: str
    ) -> tuple[Mapping[str, object], ...]: ...
