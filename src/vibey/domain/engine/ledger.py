# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The append-only, vendor-neutral event ledger (ADR-0003). This module is
pure projection logic over an in-memory event sequence -- persistence lives
in infrastructure/.

**Readers are forward compatible; writers are strict (vibey#275).** The ledger is
shared by every vibey in the fleet, and during a rolling upgrade or after a
rollback some of them are older than the rows they read. A kind this version has
no `EventKind` member for is read as an `UnrecognizedEventKind` carrying the
stored text: kept, never dropped and never raised, so it still reaches every full
ledger handed on and every digest folded over the range. Every projection here
matches kinds by identity against `EventKind` members, so an unrecognized kind
matches none of them and is skipped. Writing stays strict: a draft carries an
`EventKind`, so vibey can only ever append a kind it knows.

The same holds for the event's other closed vocabularies (vibey#287): `phase`,
`engine_id` and `provenance` are read through `vibey/domain/stored_value.py`, so a
phase, an engine or a trust class a newer vibey wrote is kept as its stored text.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import ClassVar, Final
from uuid import UUID

from vibey.domain.engine.engine import StoredEngineId
from vibey.domain.engine.interfaces.ledger_interface import EventKindParserInterface
from vibey.domain.engine.interfaces.stored_value_interface import StoredValueParserInterface
from vibey.domain.engine.phase import Phase, StoredPhase
from vibey.domain.engine.stored_value import StoredValueParser, UnrecognizedValue


class EventKind(StrEnum):
    SESSION_SEEDED = "SessionSeeded"
    TURN_REQUESTED = "TurnRequested"
    TURN_COMPLETED = "TurnCompleted"
    TOOL_INVOKED = "ToolInvoked"
    # Turn text kept for replay -- a prompt echo, an assistant message, or a
    # streamed fragment. Never a turn boundary: TURN_REQUESTED and
    # TURN_COMPLETED are exactly one each per real turn, and the budget brake
    # counts TURN_COMPLETED, so text that rides alongside a turn lands here.
    TRANSCRIPT_RECORDED = "TranscriptRecorded"
    FILE_EDITED = "FileEdited"
    VERDICT_RENDERED = "VerdictRendered"
    CAPACITY_REJECTED = "CapacityRejected"
    QUESTION_ASKED = "QuestionAsked"
    # A DESIGN stage that was considered and needs no question: the intake or an earlier answer
    # already settles it. Without a record, a stage with nothing asked reads as "not asked yet"
    # and is asked again for ever.
    STAGE_SETTLED = "StageSettled"
    ANSWER_GIVEN = "AnswerGiven"
    DECISION_RECORDED = "DecisionRecorded"
    ASSUMPTION_STATED = "AssumptionStated"
    FINDING_RAISED = "FindingRaised"
    FINDING_RESOLVED = "FindingResolved"
    ARTIFACT_PRODUCED = "ArtifactProduced"
    SAVEPOINT_CREATED = "SavePointCreated"
    HANDOFF_INITIATED = "HandoffInitiated"
    HANDOFF_ACCEPTED = "HandoffAccepted"
    PHASE_TRANSITIONED = "PhaseTransitioned"
    BUDGET_SPENT = "BudgetSpent"
    VISUAL_DESIGN_OPTED_IN = "VisualDesignOptedIn"
    VISUAL_DESIGN_DECLINED = "VisualDesignDeclined"
    VISUAL_DESIGN_ACCEPTED = "VisualDesignAccepted"
    VISUAL_DESIGN_WAIVED = "VisualDesignWaived"
    # A person decided one revision of a generated asset (accept, waive or regenerate), and the
    # visual direction was rejected (the stage routes back to DESIGN). Trusted: only a gate
    # answer writes them, and they are the evidence the visual-ready guard reads.
    VISUAL_ASSET_DECIDED = "VisualAssetDecided"
    VISUAL_DIRECTION_REJECTED = "VisualDirectionRejected"
    DEPLOYMENT_OPTED_IN = "DeploymentOptedIn"
    DEPLOYMENT_DECLINED = "DeploymentDeclined"
    # The last step of a delivered project: its work was pushed (a pull request opened, or a new
    # repository created), or the operator chose not to. Never a deployment.
    PUBLISH_COMPLETED = "PublishCompleted"
    PUBLISH_SKIPPED = "PublishSkipped"
    # A derived, append-only delivery forecast. It is not spend itself: the payload
    # carries measured usage, planned usage and the material/calculus basis.
    DELIVERY_ESTIMATE_RECORDED = "DeliveryEstimateRecorded"
    # An iteration's CDD distance and trajectory (ADR-0039).
    TRAJECTORY_RECORDED = "TrajectoryRecorded"
    # Queue priority (ADR-0054): who moved which jobs ahead, or back, and who was
    # refused. Written in the same transaction as the job rows they describe, so the
    # rows' order fields are queue state and these events are their history.
    JOB_PRIORITY_BUMPED = "JobPriorityBumped"
    JOB_PRIORITY_UNBUMPED = "JobPriorityUnbumped"
    JOB_PRIORITY_REFUSED = "JobPriorityRefused"
    # Queue reaping (ADR-0056): one event per reap -- the object, the condition, the
    # measured value, the threshold and the action. A lease reap and a dead-letter park
    # are written in the same transaction as the rows they change; a surfaced condition
    # changes nothing and is recorded once per sighting.
    QUEUE_REAPED = "QueueReaped"
    # A project's cycle cap changed (`vibey budget set` / `clear`): the field, its old and
    # new value, who named themselves and which account ran the command. Written in the
    # same transaction as the project config it describes, so the config is the cap the
    # brake enforces and these events are its history. Not spend: nothing counts it.
    BUDGET_CAP_CHANGED = "BudgetCapChanged"
    # ULTRA (ADR-0063). The operator started or stopped a project's ULTRA run (`vibey
    # ultra start` / `stop`, from the host): the latest of the two decides whether the
    # next BUILD pass runs, so Stop binds at the next pass boundary.
    ULTRA_STARTED = "UltraStarted"
    ULTRA_STOPPED = "UltraStopped"
    # One improvement pass of an ULTRA run finished with a done verdict: the work item,
    # the pass number and the job key of the pass enqueued after it. One per pass, so
    # a replayed pass is answered by its key and never runs twice.
    ULTRA_PASS_COMPLETED = "UltraPassCompleted"  # nosec B105 -- an event kind, not a secret
    # The no-cap declaration changed (`vibey budget no-cap` / `cap`): enabled or not,
    # who named themselves, the account and the device. The BudgetCapChanged pattern;
    # only a trusted event counts, so no engine can declare it.
    ULTRA_NO_CAP_CHANGED = "UltraNoCapChanged"
    # A human gate was answered (`vibey answer`, the Kubernetes operator, any client): the
    # gate, its kind, the answer, the request that answered it, who named themselves and
    # which account ran it. Written in the same transaction as the compare-and-set that
    # records the answer on the gate, so a gate is never answered without its event and a
    # refused or replayed answer writes none. Not a design answer: `AnswerGiven` closes a
    # question the design phase asked, and is written by the phase that asked it.
    GATE_ANSWERED = "GateAnswered"
    # A human gate was closed without an answer because its project was abandoned (`vibey
    # abandon`): the gate, its kind, its job, the request that closed it, why, who named
    # themselves and which account ran it. Written in the same transaction as the move into
    # abandoned and the row it closes, so an abandoned project never leaves a gate open and
    # never closes one without saying so. Nobody answered: it is not `GateAnswered`.
    GATE_WITHDRAWN = "GateWithdrawn"
    # A device was paired with the hub, or its pairing revoked (ADR-0068): the device's id,
    # the name it gave and the scopes the host granted -- never its key. Written to every
    # project's ledger, since each project's history should say who could read it. The
    # device registry is what authentication reads; these events are the history.
    HUB_DEVICE_PAIRED = "HubDevicePaired"
    HUB_DEVICE_REVOKED = "HubDeviceRevoked"
    # Failover and handback (ADR-0070). A paid engine ran out of capacity and the work
    # moved to the sovereign engine at ULTRA; a probe of the paid engine was recorded
    # (ok or not); the work went back after a successful probe. Trusted only: no engine's
    # output maps onto these kinds, and a handback is allowed only after an ok probe.
    ENGINE_FAILED_OVER = "EngineFailedOver"
    ENGINE_PROBED = "EngineProbed"
    ENGINE_HANDED_BACK = "EngineHandedBack"
    # Hybrid engine dispatch (ADR-0079). A BUILD job was held in the queue for a local
    # slot (once per job and attempt: the wait's start, the slots it found occupied); a
    # paid engine took a job as overflow (the slots, how long the job waited, the cap and
    # what was left of it -- the cap is counted from these events); `auto` recorded a
    # measurement of local-slot contention and the mode it chose. Trusted only.
    ENGINE_SLOT_WAIT_STARTED = "EngineSlotWaitStarted"
    ENGINE_OVERFLOW_SELECTED = "EngineOverflowSelected"
    ENGINE_DISPATCH_MEASURED = "EngineDispatchMeasured"
    # Gate notices. "A person was told" is evidence, never assumed: every notice about a
    # gate -- the one when it is raised (`notice` 0) and each reminder while it waits
    # (1, 2, ...) -- is recorded as delivered on at least one channel, or as undeliverable
    # with the reason (notifications disabled, no channel, none wired, or delivery
    # failed). One event per gate and notice number: a replayed sweep records nothing.
    GATE_NOTIFIED = "GateNotified"
    GATE_NOTICE_UNDELIVERABLE = "GateNoticeUndeliverable"
    # A job's handler failed: its class, the failure's signature (the detail with ids,
    # times and counters normalized away, hashed) and the attempt. The worker reads a
    # job's last few back before offering more attempts, and raises a `defect` gate
    # instead when they were all one failure (domain/defect.py).
    JOB_FAILED = "JobFailed"
    # A DESIGN research topic that was not researched: no evidence could be obtained and
    # `[design.research] on_unavailable = "record_gap"` let the phase proceed rather than
    # wait for a person. The topic, the reason and the cycle -- never a source or findings,
    # so it can never be read as research. The synthesized spec states each one.
    RESEARCH_GAP_RECORDED = "ResearchGapRecorded"
    # The hub searched the web, or fetched one page, for a principal (ADR-0102, `/api/v1/web/*`):
    # who, the outcome, the backend that answered (`searxng`, or `brave` when the query left for
    # the backup) and, for a fetch, the hosts it reached. Never the query and never a URL: the
    # record is there so a data-leak attempt through a query or a URL is visible after the fact,
    # not to keep what was asked. Written by the hub, so trusted only.
    WEB_SEARCHED = "WebSearched"
    WEB_FETCHED = "WebFetched"
    # The snapshot a run was given (SP-LOOPS Phase 4, ruling R3): recorded by vibey before
    # the engine starts, and only for an engine that takes one. Digests and counts only --
    # the run's id, the snapshot's digest and how many plugins, skills and MCP servers it
    # held -- never a server's command, URL or environment (`domain/loop_capabilities.py`).
    # Trusted only: no runner event maps onto it. It opens, closes and spends nothing.
    LOOP_CAPABILITIES_SNAPSHOTTED = "LoopCapabilitiesSnapshotted"
    # The residency bounds a tuning pass settled on (ADR-0046 section 4, `domain/residency_tuning.py`):
    # recorded by vibey, never by a runner. Trusted only. It opens, closes and spends nothing.
    RESIDENCY_TUNED = "ResidencyTuned"
    # The route a loop's selection settled on, with its measurements (ADR-0046 section 3,
    # `domain/loop_events.py`): recorded by vibey, never by a runner. Trusted only. It opens,
    # closes and spends nothing.
    LOOP_ROUTED = "LoopRouted"
    # Whenever the choice is paidloop, vibey declares it loudly (8.a, ADR-0046 section 2): the
    # paid engine chosen and every sovereign adapter in the pool with why it could not take
    # the job. Trusted only. It opens, closes and spends nothing.
    PAID_FALLBACK_DECLARED = "PaidFallbackDeclared"
    # The read prefetch a surface lane's capacity rule settled on, from its measured read
    # latencies (8.g, `domain/lane_capacity.py`). Trusted only. It opens, closes and spends
    # nothing.
    LANE_CAPACITY_CHANGED = "LaneCapacityChanged"


_KNOWN_KIND_VALUES: Final = frozenset(kind.value for kind in EventKind)


@dataclass(frozen=True, slots=True)
class UnrecognizedEventKind:
    """A stored event kind this version of vibey has no `EventKind` member for.

    A newer vibey wrote it -- the newer pods of a rolling upgrade, or the release
    a rollback stepped back from -- or an older one did and a later release
    retired the kind. Either way the row is real, append-only history. A reader
    keeps it, so it reaches every full ledger handed on and every range digest;
    what no reader can do is interpret it, so every projection skips it.

    Never names a known kind: construction refuses one, so a known event can
    never hide behind this type and slip past an `is EventKind.X` check.
    """

    value: str
    """The kind exactly as stored -- the same text a newer vibey would read as its
    own member's value, so a hash chain or a JSON record built from `.value`
    comes out identical on both versions."""

    def __post_init__(self) -> None:
        if self.value in _KNOWN_KIND_VALUES:
            raise ValueError(
                f"{self.value!r} is a known event kind; read it as EventKind({self.value!r})"
            )

    def __str__(self) -> str:
        return self.value


type LedgerEventKind = EventKind | UnrecognizedEventKind
"""What a stored event's kind reads as: a member this vibey knows, or the text of
one it does not. Narrow with `isinstance(kind, EventKind)` before using anything
only a member has (its `name`, `CLOSABLE`, a `Mapping[EventKind, ...]` key)."""


class EventKindParser:
    """Reads a stored kind. Never raises: a value this vibey knows is its
    `EventKind` member, and anything else is an `UnrecognizedEventKind` carrying
    the exact text. Matching is exact -- `event.kind` holds a member's value
    verbatim, so a case variant is not that member, it is another kind."""

    def parse(self, raw: str) -> LedgerEventKind:
        if raw in _KNOWN_KIND_VALUES:
            return EventKind(raw)
        return UnrecognizedEventKind(raw)


EVENT_KIND_PARSER: Final[EventKindParserInterface] = EventKindParser()
"""The parser every ledger reader shares. Stateless, so one instance serves."""


CLOSABLE: frozenset[EventKind] = frozenset(
    {
        EventKind.QUESTION_ASKED,
        EventKind.DECISION_RECORDED,
        EventKind.ASSUMPTION_STATED,
        EventKind.FINDING_RAISED,
    }
)

CLOSES: Mapping[EventKind, EventKind] = {
    EventKind.ANSWER_GIVEN: EventKind.QUESTION_ASKED,
    EventKind.FINDING_RESOLVED: EventKind.FINDING_RAISED,
}

# The payload field carrying the id minted for each closable/closing kind.
_ID_FIELD: Mapping[EventKind, str] = {
    EventKind.QUESTION_ASKED: "question_id",
    EventKind.ANSWER_GIVEN: "question_id",
    EventKind.DECISION_RECORDED: "decision_id",
    EventKind.ASSUMPTION_STATED: "assumption_id",
    EventKind.FINDING_RAISED: "finding_id",
    EventKind.FINDING_RESOLVED: "finding_id",
}


class Provenance(StrEnum):
    TRUSTED = "trusted"
    AGENT = "agent"
    UNTRUSTED = "untrusted"


@dataclass(frozen=True, slots=True)
class UnrecognizedProvenance(UnrecognizedValue):
    """A stored provenance this vibey has no `Provenance` member for (vibey#287).

    A trust class a newer vibey added. An older reader keeps the event and its
    stored text, but it cannot rate a trust class it does not know, so it never
    treats the event as carrying any of the three it does.
    """

    members: ClassVar[frozenset[str]] = frozenset(p.value for p in Provenance)


type StoredProvenance = Provenance | UnrecognizedProvenance
"""What a stored provenance reads as: a member, or the text of one this vibey does
not know. Narrow with `isinstance(provenance, Provenance)` before writing it."""

PROVENANCE_PARSER: Final[StoredValueParserInterface[Provenance, UnrecognizedProvenance]] = (
    StoredValueParser(Provenance, UnrecognizedProvenance)
)
"""The parser every reader of a `provenance` column shares. Stateless."""


@dataclass(frozen=True, slots=True)
class LedgerEvent:
    """One event as a reader sees it. Every closed vocabulary on it is read
    forward-compatibly -- `kind` since vibey#275, `phase`, `engine_id` and
    `provenance` since vibey#287 -- so an event a newer vibey wrote is kept whole,
    and a writer's draft (`LedgerEventDraft`) takes only members."""

    event_id: UUID
    project_id: UUID
    cycle: int
    phase: StoredPhase
    seq: int
    kind: LedgerEventKind
    engine_id: StoredEngineId | None
    job_id: UUID | None
    causation_id: UUID | None
    correlation_id: UUID
    provenance: StoredProvenance
    produced_at: datetime
    payload: Mapping[str, object]
    digest: str

    @property
    def interpretable(self) -> bool:
        """Semantic projections need a known phase and trust class. Accounting
        and lossless ledger export instead retain every event (vibey#287)."""
        return isinstance(self.phase, Phase) and isinstance(self.provenance, Provenance)


def canonical_bytes(payload: Mapping[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()


def digest_event(payload: Mapping[str, object]) -> str:
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def digest_range(events: Sequence[LedgerEvent]) -> str:
    """Order-sensitive Merkle-ish fold. Rule R6 depends on this."""
    h = hashlib.sha256()
    for e in sorted(events, key=lambda x: x.seq):
        h.update(str(e.seq).encode())
        h.update(b"\x00")
        h.update(e.digest.encode())
    return h.hexdigest()


def open_items(events: Sequence[LedgerEvent], kind: EventKind) -> tuple[str, ...]:
    """Ids opened by `kind` and not yet closed or superseded. The gate's
    primitive."""
    if kind not in CLOSABLE:
        raise ValueError(f"{kind} is not a closable event kind")

    closing_kind = next((k for k, closes in CLOSES.items() if closes is kind), None)
    id_field = _ID_FIELD[kind]

    opened: dict[str, int] = {}
    for e in sorted(events, key=lambda x: x.seq):
        if not e.interpretable:
            continue
        if e.kind is kind:
            item_id = str(e.payload[id_field])
            opened[item_id] = e.seq
            if kind is EventKind.DECISION_RECORDED:
                superseded = e.payload.get("supersedes")
                if superseded is not None:
                    opened.pop(str(superseded), None)
        elif closing_kind is not None and e.kind is closing_kind:
            item_id = str(e.payload[id_field])
            opened.pop(item_id, None)

    return tuple(sorted(opened, key=lambda item_id: opened[item_id]))
