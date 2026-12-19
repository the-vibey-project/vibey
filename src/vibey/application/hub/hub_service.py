# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub's use cases: every read and every action a hub client can ask for.

`vibey serve` (ADR-0067) exposes these over HTTP. Each use case does three things, in
this order, and nothing else:

1. **Authorise.** The principal's scopes are checked against the action through the one
   domain policy (`domain/hub_scope.py`), before anything is read. Deny by default.
2. **Delegate.** The work goes to the service or repository the CLI already uses --
   answering through `GateAnswerService` (the compare-and-set of #1147), bumping through
   `QueuePriorityService` (its grant, ADR-0054), budgets through `ProjectBudgetService`
   read-only. The hub owns no query and no write of its own, so it cannot drift from the
   CLI and cannot route around a check the CLI makes.
3. **Render.** The result becomes a document through `HubDocumentsInterface`, which
   `vibey serve` builds from the CLI's own presenters: one JSON contract for both.

A bump is always requested as the declared queue source `HUB_QUEUE_SOURCE`, so the host's
`vibey.toml` decides whether the hub may reorder at all (`[queue.priority] sources`); a
device's `bump` scope is necessary and never sufficient.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Final
from uuid import UUID

from vibey.application.dto import HubPrincipal, HumanGateRecord, ProjectRecord
from vibey.application.hub.interfaces.hub_service_interface import (
    HubDocument,
    HubDocumentsInterface,
    HubProbesInterface,
)
from vibey.application.hub.interfaces.lifecycle_interface import ProjectLifecycleInterface
from vibey.application.interfaces.gate_answer import GateAnswerServiceInterface
from vibey.application.interfaces.gates import GateLookup, HumanGateRepository
from vibey.application.interfaces.ledger import LedgerRangeReader, LedgerSearch
from vibey.application.interfaces.project_budget import ProjectBudgetServiceInterface
from vibey.application.interfaces.projects import ProjectReader
from vibey.application.interfaces.queue_priority import QueuePriorityServiceInterface
from vibey.domain.errors import LifecycleInvalid, UnknownGate, UnknownProject
from vibey.domain.host_tools import UUID_RE
from vibey.domain.hub_chat import HUB_CHAT, ChatIntent
from vibey.domain.hub_digest import (
    DIGEST_EVENT_LIMIT,
    HUB_DIGEST,
    NOTABLE_EVENTS,
    DigestEvent,
    DigestGate,
    DigestJob,
    DigestProject,
)
from vibey.domain.hub_scope import HUB_SCOPES, HubAction, HubForbidden
from vibey.domain.interfaces.hub_chat_interface import HubChatInterface
from vibey.domain.interfaces.hub_digest_interface import HubDigestInterface
from vibey.domain.interfaces.hub_scope_interface import HubScopePolicyInterface
from vibey.domain.interfaces.ledger_query_interface import (
    ActorResolverInterface,
    EventKindResolverInterface,
)
from vibey.domain.ledger import EventKind, LedgerEvent
from vibey.domain.ledger_query import ACTORS, DEFAULT_SEARCH_LIMIT, EVENT_KINDS, LedgerQuery

PROJECT_NAME: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
"""A project name a device may choose: it becomes a folder name on the host, so no slash, no
leading dot or dash, and short (ADR-0091)."""

MAX_INTAKE: Final = 4000
"""The most characters of "what to build" a device may send."""

MAX_REASON: Final = 500
"""The most characters of a reason for unwinding a project."""

HUB_QUEUE_SOURCE: Final = "vibey-hub"
"""The queue source every hub bump is requested as. The host admits it, or not, in
`[queue.priority] sources` (ADR-0054)."""


class HubService:
    """Declared by `interfaces/hub_service_interface.py::HubServiceInterface`."""

    def __init__(
        self,
        *,
        projects: ProjectReader,
        gates: HumanGateRepository,
        gate_lookup: GateLookup,
        gate_answers: GateAnswerServiceInterface,
        budgets: ProjectBudgetServiceInterface,
        queue: QueuePriorityServiceInterface,
        ledger: LedgerSearch,
        ledger_range: LedgerRangeReader,
        documents: HubDocumentsInterface,
        probes: HubProbesInterface,
        lifecycle: ProjectLifecycleInterface,
        policy: HubScopePolicyInterface = HUB_SCOPES,
        kinds: EventKindResolverInterface = EVENT_KINDS,
        actors: ActorResolverInterface = ACTORS,
        chat: HubChatInterface = HUB_CHAT,
        digests: HubDigestInterface = HUB_DIGEST,
    ) -> None:
        self._projects = projects
        self._gates = gates
        self._gate_lookup = gate_lookup
        self._gate_answers = gate_answers
        self._budgets = budgets
        self._queue = queue
        self._ledger = ledger
        self._range = ledger_range
        self._documents = documents
        self._probes = probes
        self._lifecycle = lifecycle
        self._policy = policy
        self._kinds = kinds
        self._actors = actors
        self._chat = chat
        self._digests = digests

    async def projects(self, principal: HubPrincipal) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        projects = await self._projects.list_all()
        gates = await self._gates.open_all()
        return self._documents.projects(projects, Counter(gate.project_id for gate in gates))

    async def status(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        await self._project(project_id)
        return await self._probes.status(project_id)

    async def gates(self, principal: HubPrincipal, project_id: UUID | None) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        projects: Sequence[ProjectRecord]
        if project_id is None:
            # Gates first: a gate never outlives its project (ON DELETE CASCADE), so every
            # project a gate read here names is still there to be read next.
            gates = await self._gates.open_all()
            projects = await self._projects.list_all()
        else:
            projects = (await self._project(project_id),)
            gates = await self._gates.open_for_project(project_id)
        names = {project.project_id: project.name for project in projects}
        listed = tuple(gate for gate in gates if gate.project_id in names)
        return self._documents.gates(listed, names)

    async def digest(self, principal: HubPrincipal, project_id: UUID | None) -> HubDocument:
        """One project's progress in a few plain sentences (ADR-0108), composed from the same
        reads the CLI makes: the project, its queue, its open gates and its latest notable
        ledger events. With no `project_id` it is the newest project, as a CLI command given
        no PROJECT_ID acts on; with no project at all it says so rather than failing."""
        self._authorise(principal, HubAction.READ)
        project = (
            await self._project(project_id)
            if project_id is not None
            else await self._projects.get_latest()
        )
        if project is None:
            return self._digests.compose(None, (), (), ())
        entries = await self._queue.queue(project.project_id)
        gates = await self._gates.open_for_project(project.project_id)
        found = await self._ledger.search(
            project.project_id,
            LedgerQuery(kinds=frozenset(NOTABLE_EVENTS), limit=DIGEST_EVENT_LIMIT),
        )
        return self._digests.compose(
            DigestProject(
                project_id=str(project.project_id),
                name=project.name,
                phase=project.phase.value,
                cycle=project.cycle,
                max_cycles=project.max_cycles,
            ),
            [DigestJob(kind=entry.job.kind, state=entry.job.state.value) for entry in entries],
            [self._digest_event(event) for event in found.events],
            [
                DigestGate(
                    gate_id=str(gate.gate_id),
                    kind=gate.kind,
                    prompt=gate.prompt,
                    options=gate.options,
                )
                for gate in gates
            ],
        )

    @staticmethod
    def _digest_event(event: LedgerEvent) -> DigestEvent:
        moved_to = event.payload.get("to") if event.kind == EventKind.PHASE_TRANSITIONED else None
        return DigestEvent(
            kind=event.kind.value,
            at=event.produced_at.isoformat(),
            detail=moved_to if isinstance(moved_to, str) else None,
        )

    async def answer_gate(
        self,
        principal: HubPrincipal,
        gate_id: UUID,
        answer: Mapping[str, object],
        *,
        request_id: str | None,
    ) -> HubDocument:
        # `answer` is the least any answer needs; a spending gate needs `spend` too. The
        # gate is read by id whatever its state -- open, or answered by this request before
        # (a replay) -- so the kind check can never be skipped. A gate's kind is fixed when
        # it is raised, so the kind read here is the kind the answer acts on. The deployment
        # opt-in is a plain `choice` gate, so it is told apart by its options too: an
        # `answer`-only principal (the agent's default) can decline deployment, never opt in.
        self._authorise(principal, HubAction.ANSWER_GATE)
        gate = await self._gate_lookup.get(gate_id)
        if gate is None:
            raise UnknownGate(f"no gate {gate_id}")
        self._authorise(principal, self._policy.action_for_gate(gate.kind, gate.options, answer))
        outcome = await self._gate_answers.answer(
            gate_id, answer, by=principal.name, request_id=request_id
        )
        return self._documents.answered(outcome)

    async def budget(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        await self._project(project_id)
        return self._documents.budget(await self._budgets.show(project_id))

    async def queue(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        await self._project(project_id)
        return self._documents.queue(project_id, await self._queue.queue(project_id))

    async def bump(self, principal: HubPrincipal, project_id: UUID, job_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.BUMP_JOB)
        await self._project(project_id)
        change = await self._queue.bump(project_id, job_id, source=HUB_QUEUE_SOURCE)
        return self._documents.bumped(change)

    async def create_project(self, principal: HubPrincipal, name: str, intake: str) -> HubDocument:
        self._authorise(principal, HubAction.RUN_WORK)
        if PROJECT_NAME.fullmatch(name) is None:
            raise LifecycleInvalid(
                "a project name is letters, digits, dots, dashes and underscores, starts with a "
                "letter or digit, and is at most 64 characters"
            )
        if len(intake) > MAX_INTAKE:
            raise LifecycleInvalid(f"what to build is at most {MAX_INTAKE} characters")
        return await self._lifecycle.create(name, intake.strip())

    async def start_work(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.RUN_WORK)
        await self._project(project_id)
        return await self._lifecycle.start_work(project_id)

    async def pause_work(self, principal: HubPrincipal, project_id: UUID) -> HubDocument:
        self._authorise(principal, HubAction.RUN_WORK)
        await self._project(project_id)
        return await self._lifecycle.pause_work(project_id)

    async def abandon_project(
        self, principal: HubPrincipal, project_id: UUID, reason: str, *, dry_run: bool
    ) -> HubDocument:
        self._authorise(principal, HubAction.RUN_WORK)
        why = reason.strip()
        if not why or len(why) > MAX_REASON:
            raise LifecycleInvalid(f"say why, in 1 to {MAX_REASON} characters")
        await self._project(project_id)
        return await self._lifecycle.abandon(project_id, why, by=principal.name, dry_run=dry_run)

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
        self._authorise(principal, HubAction.READ)
        query = LedgerQuery(
            actor=None if actor is None else self._actors.resolve(actor),
            kinds=frozenset(self._kinds.resolve(label) for label in kinds),
            text=text,
            limit=limit,
        )
        await self._project(project_id)
        return self._documents.ledger(project_id, await self._ledger.search(project_id, query))

    def loops(self, principal: HubPrincipal) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        return self._probes.loops()

    def lanes(self, principal: HubPrincipal) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        return self._probes.lanes()

    async def doctor(self, principal: HubPrincipal) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        return await self._probes.doctor()

    async def ledger_after(
        self, principal: HubPrincipal, project_id: UUID, *, after: int, limit: int
    ) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        await self._project(project_id)
        events = await self._range.range(project_id, from_seq=after + 1, to_seq=after + limit)
        return self._documents.events(project_id, events)

    def lane_tail(self, principal: HubPrincipal, events_path: str, after: int) -> HubDocument:
        self._authorise(principal, HubAction.READ)
        return self._probes.lane_tail(events_path, after)

    async def chat(
        self,
        principal: HubPrincipal,
        message: str,
        *,
        project_id: UUID | None = None,
        request_id: str | None = None,
    ) -> HubDocument:
        open_records: Sequence[HumanGateRecord] = ()
        if self._policy.permits(principal.scopes, HubAction.READ):
            if project_id is not None:
                await self._project(project_id)
                open_records = await self._gates.open_for_project(project_id)
            else:
                open_records = await self._gates.open_all()
        open_dicts = [self._gate_dict(g) for g in open_records]
        intent = self._chat.parse(message, project_id=project_id, open_gates=open_dicts)
        if intent.kind == "help":
            self._authorise(principal, HubAction.READ)
            return self._chat.summarize_turn(
                intent=intent,
                tool_calls=(),
                gates=open_dicts,
                project_id=project_id,
            )
        tool_call, active_pid = await self._run_chat_intent(
            principal, intent, fallback_project_id=project_id, request_id=request_id
        )
        refreshed: Sequence[HumanGateRecord] = ()
        if self._policy.permits(principal.scopes, HubAction.READ):
            if active_pid is not None:
                refreshed = await self._gates.open_for_project(active_pid)
            else:
                refreshed = await self._gates.open_all()
        return self._chat.summarize_turn(
            intent=intent,
            tool_calls=(tool_call,),
            gates=[self._gate_dict(g) for g in refreshed],
            project_id=active_pid,
        )

    async def _run_chat_intent(
        self,
        principal: HubPrincipal,
        intent: ChatIntent,
        *,
        fallback_project_id: UUID | None,
        request_id: str | None,
    ) -> tuple[dict[str, object], UUID | None]:
        kind = intent.kind
        pid: UUID | None = intent.project_id or fallback_project_id
        if kind == "projects":
            return (
                {
                    "name": "vibey_projects",
                    "arguments": {},
                    "result": await self.projects(principal),
                },
                pid,
            )
        if kind == "status":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_status",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.status(principal, project_id_val),
                },
                project_id_val,
            )
        if kind == "digest":
            digest_args = (
                {"project_id": str(intent.project_id)} if intent.project_id is not None else {}
            )
            return (
                {
                    "name": "vibey_digest",
                    "arguments": digest_args,
                    "result": await self.digest(principal, intent.project_id),
                },
                intent.project_id,
            )
        if kind == "gates":
            args = {"project_id": str(intent.project_id)} if intent.project_id is not None else {}
            return (
                {
                    "name": "vibey_gates",
                    "arguments": args,
                    "result": await self.gates(principal, intent.project_id),
                },
                intent.project_id,
            )
        if kind == "answer_gate":
            gate_id_val = intent.gate_id or UUID(int=0)
            answer_map = intent.answer
            if answer_map is None:
                gate = await self._gate_lookup.get(gate_id_val)
                if gate is None:
                    raise UnknownGate(f"no gate {gate_id_val}")
                answer_map = self._chat.parse_gate_answer(gate.kind, intent.raw_answer or "")
            result = await self.answer_gate(
                principal, gate_id_val, answer_map, request_id=request_id
            )
            return (
                {
                    "name": "vibey_answer_gate",
                    "arguments": {"gate_id": str(gate_id_val), "answer": dict(answer_map)},
                    "result": result,
                },
                pid,
            )
        if kind == "budget":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_budget",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.budget(principal, project_id_val),
                },
                project_id_val,
            )
        if kind == "queue":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_queue",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.queue(principal, project_id_val),
                },
                project_id_val,
            )
        if kind == "ledger":
            project_id_val = intent.project_id or UUID(int=0)
            args = {"project_id": str(project_id_val)}
            if intent.text is not None:
                args["text"] = intent.text
            return (
                {
                    "name": "vibey_ledger",
                    "arguments": args,
                    "result": await self.ledger(
                        principal,
                        project_id_val,
                        text=intent.text,
                        kinds=(),
                        actor=None,
                        limit=DEFAULT_SEARCH_LIMIT,
                    ),
                },
                project_id_val,
            )
        if kind == "loops":
            return (
                {"name": "vibey_loops", "arguments": {}, "result": self.loops(principal)},
                pid,
            )
        if kind == "lanes":
            return (
                {"name": "vibey_lanes", "arguments": {}, "result": self.lanes(principal)},
                pid,
            )
        if kind == "doctor":
            return (
                {"name": "vibey_doctor", "arguments": {}, "result": await self.doctor(principal)},
                pid,
            )
        if kind == "start_project":
            name_val = intent.name or ""
            created = await self.create_project(principal, name_val, intent.intake)
            new_pid = pid
            raw_pid = created.get("project_id") if isinstance(created, Mapping) else None
            if isinstance(raw_pid, str) and UUID_RE.fullmatch(raw_pid):
                new_pid = UUID(raw_pid)
            return (
                {
                    "name": "vibey_start_project",
                    "arguments": {"name": name_val, "intake": intent.intake},
                    "result": created,
                },
                new_pid,
            )
        if kind == "start_work":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_start_work",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.start_work(principal, project_id_val),
                },
                project_id_val,
            )
        if kind == "pause_work":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_pause_work",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.pause_work(principal, project_id_val),
                },
                project_id_val,
            )
        project_id_val = intent.project_id or UUID(int=0)
        return (
            {
                "name": "vibey_abandon_project",
                "arguments": {
                    "project_id": str(project_id_val),
                    "reason": intent.reason,
                    "dry_run": intent.dry_run,
                },
                "result": await self.abandon_project(
                    principal, project_id_val, intent.reason, dry_run=intent.dry_run
                ),
            },
            project_id_val,
        )

    @staticmethod
    def _gate_dict(gate: HumanGateRecord) -> dict[str, object]:
        return {
            "gate_id": str(gate.gate_id),
            "project_id": str(gate.project_id),
            "kind": gate.kind,
            "prompt": gate.prompt,
            "options": list(gate.options),
            "default_answer": gate.default_answer,
        }

    def _authorise(self, principal: HubPrincipal, action: HubAction) -> None:
        if not self._policy.permits(principal.scopes, action):
            raise HubForbidden(f"{principal.name} may not {action.value}")

    async def _project(self, project_id: UUID) -> ProjectRecord:
        project = await self._projects.get(project_id)
        if project is None:
            raise UnknownProject(f"unknown project {project_id}")
        return project
