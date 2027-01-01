# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.hub_principal import HubPrincipal

type HubDocument = object


@runtime_checkable
class HubServiceInterface(Protocol):
    """Every use case the hub offers. Each checks the principal's scopes first and
    raises `HubForbidden` when they do not permit it, before anything is read or written;
    `UnknownProject` when the project named does not exist."""

    async def projects(self, principal: HubPrincipal) -> HubDocument:
        """Every project, newest first, with its open-gate count. Needs `view`."""
        ...

    async def status(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        """One project's phase, queue depth and engine circuits. Needs `view`."""
        ...

    async def gates(self, principal: HubPrincipal, project_id: UUID | None) -> HubDocument:
        """Open gates, every project's or one project's, oldest first. Needs `view`."""
        ...

    async def digest(self, principal: HubPrincipal, project_id: UUID | None) -> HubDocument:
        """One project's progress for an agent to narrate (ADR-0108): name and phase, what is
        running or queued, the latest notable ledger events in words, and each open gate with
        who may answer it. No `project_id` means the newest project; no project at all is said,
        not raised. Needs `view`. Raises `HubForbidden`, or `UnknownProject` for a named project
        that does not exist."""
        ...

    async def answer_gate(
        self,
        principal: HubPrincipal,
        gate_id: UUID,
        answer: Mapping[str, object],
        *,
        request_id: str | None,
    ) -> HubDocument:
        """Answers a gate once through the one answering service (#1147), recorded under
        the principal's name. Needs `answer`, or `spend` for a spending gate."""
        ...

    async def budget(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        """A project's caps and spend. Read only: no route changes a cap. Needs `view`."""
        ...

    async def queue(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        """A project's queue, claim order. Needs `view`."""
        ...

    async def bump(self, principal: HubPrincipal, project_id: UUID, job_id: UUID) -> HubDocument:
        """Moves a queued job to the front, through the queue-priority grant. Needs `bump`."""
        ...

    async def ledger(
        self,
        principal: HubPrincipal,
        project_id: UUID,
        *,
        text: str | None,
        kinds: Sequence[str],
        actor: str | None,
        limit: int,
    ) -> HubDocument:
        """Searches a project's ledger. Needs `view`."""
        ...

    async def create_project(
        self,
        principal: HubPrincipal,
        name: str,
        intake: str,
        *,
        build: bool = False,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
        no_deploy: bool = False,
    ) -> HubDocument:
        """Starts a project from a name and what to build; the host chooses the folder
        (ADR-0091). Needs `run`."""
        ...

    async def skip_design(
        self,
        principal: HubPrincipal,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
    ) -> HubDocument: ...

    async def start_work(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        """Starts the project's own worker. Needs `run`."""
        ...

    async def pause_work(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        """Stops the project's own workers and no one else's. Needs `run`."""
        ...

    async def abandon_project(
        self, principal: HubPrincipal, project_id: UUID, reason: str, *, dry_run: bool
    ) -> HubDocument:
        """Unwinds a project for good under the principal's name, or with `dry_run` says what
        it would cancel. Needs `run`."""
        ...

    def loops(self, principal: HubPrincipal) -> HubDocument:
        """The loops, engines and efforts. Needs `view`."""
        ...

    def lanes(self, principal: HubPrincipal) -> HubDocument:
        """The lanes on this computer. Needs `view`."""
        ...

    async def doctor(self, principal: HubPrincipal) -> HubDocument:
        """The hub's own checks. Needs `view`."""
        ...

    async def ledger_after(
        self, principal: HubPrincipal, project_id: UUID, *, after: int, limit: int
    ) -> HubDocument:
        """Up to `limit` events with seq greater than `after`, oldest first -- the live
        feed's catch-up and every page after it. A position, never a time. Needs `view`."""
        ...

    def lane_tail(self, principal: HubPrincipal, events_path: str, after: int) -> HubDocument:
        """A lane's lines after byte `after`. Needs `view`."""
        ...

    async def chat(
        self,
        principal: HubPrincipal,
        message: str,
        *,
        project_id: UUID | None = ...,
        request_id: str | None = ...,
    ) -> HubDocument:
        """Runs a conversational or `/` command turn over the hub's tool catalogue, checking
        the principal's scopes for the underlying action. Returns a structured chat turn
        (`reply`, `tool_calls`, `gates`, `project_id`)."""
        ...
