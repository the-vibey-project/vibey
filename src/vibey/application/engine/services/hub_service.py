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

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Final
from uuid import UUID

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.hub_service_interface_support import HubDocument
from vibey.application.engine.services.interfaces.gate_answer_service_interface import (
    GateAnswerServiceInterface,
)
from vibey.application.engine.services.interfaces.gate_lookup_interface import GateLookupInterface
from vibey.application.engine.services.interfaces.hub_documents_interface import (
    HubDocumentsInterface,
)
from vibey.application.engine.services.interfaces.hub_probes_interface import HubProbesInterface
from vibey.application.engine.services.interfaces.hub_service_interface import HubServiceInterface
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_range_reader_interface import (
    LedgerRangeReaderInterface,
)
from vibey.application.engine.services.interfaces.ledger_search_interface import (
    LedgerSearchInterface,
)
from vibey.application.engine.services.interfaces.project_budget_service_interface import (
    ProjectBudgetServiceInterface,
)
from vibey.application.engine.services.interfaces.project_lifecycle_interface import (
    ProjectLifecycleInterface,
)
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.application.engine.services.interfaces.queue_priority_service_interface import (
    QueuePriorityServiceInterface,
)
from vibey.domain.engine.models.chat_intent import ChatIntent
from vibey.domain.engine.models.digest_event import DigestEvent
from vibey.domain.engine.models.digest_gate import DigestGate
from vibey.domain.engine.models.digest_job import DigestJob
from vibey.domain.engine.models.digest_project import DigestProject
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.services.host_tools import HostTools
from vibey.domain.engine.services.hub_chat import HubChat
from vibey.domain.engine.services.hub_digest import HubDigest
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.actor_resolver_interface import ActorResolverInterface
from vibey.domain.engine.services.interfaces.event_kind_resolver_interface import (
    EventKindResolverInterface,
)
from vibey.domain.engine.services.interfaces.hub_chat_interface import HubChatInterface
from vibey.domain.engine.services.interfaces.hub_digest_interface import HubDigestInterface
from vibey.domain.engine.services.interfaces.hub_scope_policy_interface import (
    HubScopePolicyInterface,
)
from vibey.domain.engine.services.ledger_query import LedgerQuery


class HubService(HubServiceInterface):
    """Declared by `interfaces/hub_service_interface.py::HubServiceInterface`."""

    PROJECT_NAME: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

    """A project name a device may choose: it becomes a folder name on the host, so no slash, no
leading dot or dash, and short (ADR-0091)."""

    MAX_INTAKE: Final = 4000
    NO_DEVICE_COMMANDS: Final = (
        "this host has not allowed commands from a device: leave out check and plan, or set "
        "[hub] device_commands = true in vibey.toml on the host"
    )
    MAX_CHECKS: Final = 10
    MAX_CHECK_CHARS: Final = 1_000
    MAX_PLAN_CHARS: Final = 64_000

    """The most characters of "what to build" a device may send."""

    MAX_REASON: Final = 500

    """The most characters of a reason for unwinding a project."""

    HUB_QUEUE_SOURCE: Final = "vibey-hub"

    """The queue source every hub bump is requested as. The host admits it, or not, in
`[queue.priority] sources` (ADR-0054)."""

    def __init__(
        self,
        *,
        projects: ProjectReaderInterface,
        gates: HumanGateRepositoryInterface,
        gate_lookup: GateLookupInterface,
        gate_answers: GateAnswerServiceInterface,
        budgets: ProjectBudgetServiceInterface,
        queue: QueuePriorityServiceInterface,
        ledger: LedgerSearchInterface,
        ledger_range: LedgerRangeReaderInterface,
        documents: HubDocumentsInterface,
        probes: HubProbesInterface,
        lifecycle: ProjectLifecycleInterface,
        device_commands: bool = False,
        policy: HubScopePolicyInterface = HubScopeSupport.hub_scopes(),
        kinds: EventKindResolverInterface = LedgerQuery.event_kinds(),
        actors: ActorResolverInterface = LedgerQuery.actors(),
        chat: HubChatInterface = HubChat.hub_chat(),
        digests: HubDigestInterface = HubDigest.hub_digest(),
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
        self._device_commands = device_commands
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
            LedgerQuery(
                kinds=frozenset(HubDigest.NOTABLE_EVENTS), limit=HubDigest.DIGEST_EVENT_LIMIT
            ),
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
        # it is raised, so the kind read here is the kind the answer acts on.
        self._authorise(principal, HubAction.ANSWER_GATE)
        gate = await self._gate_lookup.get(gate_id)
        if gate is None:
            raise UnknownGate(f"no gate {gate_id}")
        self._authorise(principal, self._policy.action_for_gate(gate.kind, gate.options))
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
        change = await self._queue.bump(project_id, job_id, source=HubService.HUB_QUEUE_SOURCE)
        return self._documents.bumped(change)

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
        self._authorise(principal, HubAction.RUN_WORK)
        if HubService.PROJECT_NAME.fullmatch(name) is None:
            raise LifecycleInvalid(
                "a project name is letters, digits, dots, dashes and underscores, starts with a "
                "letter or digit, and is at most 64 characters"
            )
        if len(intake) > HubService.MAX_INTAKE:
            raise LifecycleInvalid(f"what to build is at most {HubService.MAX_INTAKE} characters")
        self._bounded(checks, plan)
        return await self._lifecycle.create(
            name,
            intake.strip(),
            build=build,
            checks=tuple(checks),
            plan=plan,
            no_deploy=no_deploy,
        )

    async def skip_design(
        self,
        principal: HubPrincipal,
        project_id: UUID,
        *,
        checks: Sequence[str] = (),
        plan: Mapping[str, object] | None = None,
    ) -> HubDocument:
        self._authorise(principal, HubAction.RUN_WORK)
        self._bounded(checks, plan)
        await self._project(project_id)
        return await self._lifecycle.skip_design(
            project_id, checks=tuple(checks), plan=plan, by=principal.name
        )

    def _bounded(self, checks: Sequence[str], plan: Mapping[str, object] | None) -> None:
        """Checks and a plan name commands this host will run, so a device may send them only
        where the host says so; then they are bounded before anything runs."""
        if (checks or plan is not None) and not self._device_commands:
            raise LifecycleUnavailable(HubService.NO_DEVICE_COMMANDS)
        if len(checks) > HubService.MAX_CHECKS or any(
            not check.strip() or len(check) > HubService.MAX_CHECK_CHARS for check in checks
        ):
            raise LifecycleInvalid(
                f"give at most {HubService.MAX_CHECKS} checks, each a command of 1 to "
                f"{HubService.MAX_CHECK_CHARS} characters"
            )
        if plan is not None and len(json.dumps(plan)) > HubService.MAX_PLAN_CHARS:
            raise LifecycleInvalid(f"a plan is at most {HubService.MAX_PLAN_CHARS} characters")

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
        if not why or len(why) > HubService.MAX_REASON:
            raise LifecycleInvalid(f"say why, in 1 to {HubService.MAX_REASON} characters")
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
                        limit=LedgerQuery.DEFAULT_SEARCH_LIMIT,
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
            created = await self.create_project(
                principal,
                name_val,
                intent.intake,
                build=intent.build,
                no_deploy=intent.no_deploy,
            )
            new_pid = pid
            raw_pid = created.get("project_id") if isinstance(created, Mapping) else None
            if isinstance(raw_pid, str) and HostTools.UUID_RE.fullmatch(raw_pid):
                new_pid = UUID(raw_pid)
            return (
                {
                    "name": "vibey_start_project",
                    "arguments": {"name": name_val, "intake": intent.intake}
                    | ({"build": True} if intent.build else {})
                    | ({"no_deploy": True} if intent.no_deploy else {}),
                    "result": created,
                },
                new_pid,
            )
        if kind == "skip_design":
            project_id_val = intent.project_id or UUID(int=0)
            return (
                {
                    "name": "vibey_skip_design",
                    "arguments": {"project_id": str(project_id_val)},
                    "result": await self.skip_design(principal, project_id_val),
                },
                project_id_val,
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
