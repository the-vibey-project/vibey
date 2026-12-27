# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresHumanGateRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
    from vibey.application.engine.contracts.human_gate_request import HumanGateRequest


@runtime_checkable
class PostgresHumanGateRepositoryInterface(Protocol):
    async def raise_gate(
        self, project_id: UUID, job_id: UUID | None, request: HumanGateRequest
    ) -> HumanGateRecord: ...

    async def answer(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None = ...,
        request_id: str | None = ...,
    ) -> HumanGateRecord: ...

    async def answer_once(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None,
        request_id: str,
    ) -> GateAnswerOutcome: ...

    async def get(self, gate_id: UUID) -> HumanGateRecord | None: ...

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]: ...

    async def open_all(self) -> tuple[HumanGateRecord, ...]: ...

    async def latest_for_job(
        self, job_id: UUID, *, include_queue_gates: bool = ...
    ) -> HumanGateRecord | None: ...
