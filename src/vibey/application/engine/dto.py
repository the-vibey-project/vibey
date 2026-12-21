# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Data transfer objects crossing the application/infrastructure boundary.
Unlike domain/ types these may be mutated by callers and are not required to
be pure -- they are shapes, not behavior."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from uuid import UUID

from vibey.capabilities.runners.bundle import BundleSpec
from vibey.domain.engine.budget import BudgetLedger
from vibey.domain.engine.circuit import StoredCircuitState
from vibey.domain.engine.effort import Effort
from vibey.domain.engine.engine import (
    EngineDescriptor,
    EngineId,
    EngineTier,
    IsolationLevel,
    JobRequirement,
    Loop,
    StoredEngineId,
)
from vibey.domain.engine.failover import FailoverStatus
from vibey.domain.engine.gate_notice import GateNotice
from vibey.domain.engine.handoff import GateResult, HandoffBrief
from vibey.domain.engine.hub_scope import HubScope
from vibey.domain.engine.interfaces.budget_caps_interface import (
    CapChangeInterface,
    CapHistoryEntryInterface,
)
from vibey.domain.engine.job import FailureClass, StoredJobState
from vibey.domain.engine.phase import Phase, StoredPhase
from vibey.domain.engine.queue_reap import PolicyOutcome, ReapVerdict
from vibey.domain.engine.run_input import RunInputsSettings
from vibey.domain.engine.session_principal import SessionPrincipal
from vibey.domain.engine.session_web_state import WebState


@dataclass(frozen=True, slots=True)
class EnqueueRequest:
    project_id: UUID
    cycle: int
    phase: Phase
    kind: str
    idempotency_key: str
    payload: Mapping[str, object] = field(default_factory=dict)
    requirement: Mapping[str, object] = field(default_factory=dict)
    # No `priority`: a bump, through the grant, is the only way to reorder the queue
    # (ADR-0054). A priority on the request would be a second way with no grant.
    work_item_id: str | None = None
    max_attempts: int = 7
    run_after: datetime | None = None
    depends_on: tuple[UUID, ...] = ()
    depends_on_keys: tuple[str, ...] = ()
    """Dependencies named by idempotency key (same project) rather than job id:
    the only way to name a job whose id does not exist yet, i.e. an earlier
    request of the same `JobRepository.enqueue_batch`. Resolved inside the
    enqueue's own transaction; a key that names no job raises LookupError."""


@dataclass(frozen=True, slots=True)
class ProjectRecord:
    """A project row. `phase` is read forward-compatibly (vibey#287): a phase a
    newer vibey added comes back as an `UnrecognizedPhase`, and a worker that meets
    one declines the project rather than guessing what the phase means."""

    project_id: UUID
    name: str
    repo_path: Path
    phase: StoredPhase
    cycle: int
    max_cycles: int
    config: Mapping[str, object]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class JobRecord:
    """A job row. `phase` and `state` are read forward-compatibly (vibey#287);
    the claim never hands a worker a job whose phase it does not know."""

    id: UUID
    project_id: UUID
    cycle: int
    phase: StoredPhase
    kind: str
    state: StoredJobState
    priority: int
    work_item_id: str | None
    payload: Mapping[str, object]
    requirement: Mapping[str, object]
    idempotency_key: str
    attempts: int
    max_attempts: int
    run_after: datetime
    lease_owner: str | None
    lease_expires_at: datetime | None
    assigned_engine: str | None
    last_error: Mapping[str, object] | None
    created_at: datetime
    updated_at: datetime
    bump_seq: int | None = None
    """The job's place among bumped jobs (ADR-0054), or None in normal order. Last,
    with a default, so a record built before the column existed still builds."""
    bump_named: bool = False
    """True when bumped (or enqueued prioritised) by name and not since un-bumped; false
    for a job pulled into the lane as a named job's dependency (ADR-0054)."""


@dataclass(frozen=True, slots=True)
class QueueEntry:
    """One job as `vibey queue list` shows it: the row, and the dependencies it
    still waits on (not yet succeeded), which the claim will not jump."""

    job: JobRecord
    waiting_on: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class HumanGateRequest:
    kind: str
    prompt: str
    options: tuple[str, ...] = ()
    default_answer: str | None = None
    timeout_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class HumanGateRecord:
    gate_id: UUID
    project_id: UUID
    job_id: UUID | None
    kind: str
    prompt: str
    options: tuple[str, ...]
    default_answer: str | None
    answer: Mapping[str, object] | None
    raised_at: datetime
    timeout_at: datetime | None
    answered_at: datetime | None
    answered_by: str | None
    answer_request_id: str | None = None
    """The id of the request that answered the gate; `None` while open, and for a gate
    answered before answers carried one. The same id replayed is a no-op."""


@dataclass(frozen=True, slots=True)
class AbandonmentReport:
    """What abandoning a project did -- or, for a dry run, would do.

    `project` is the row as it now stands; `left` is the phase it was in before, the same
    as `project.phase` when nothing moved. `jobs` are the unsettled jobs cancelled (or
    that would be), as they stood before; `gates` are the open gates withdrawn (or that
    would be), as they stood before. `written` is whether anything was written: never
    for a dry run, and never for a project already abandoned. `reason`, `by` and
    `account` are the attribution the abandonment is (or would be) recorded under.
    """

    project: ProjectRecord
    left: StoredPhase
    already_abandoned: bool
    written: bool
    jobs: tuple[JobRecord, ...] = ()
    gates: tuple[HumanGateRecord, ...] = ()
    reason: str | None = None
    by: str | None = None
    account: str | None = None


@dataclass(frozen=True, slots=True)
class GateAnswerOutcome:
    """What answering a gate did: the gate as it now stands, and whether this request
    had already answered it (`replayed`), in which case nothing was written."""

    record: HumanGateRecord
    replayed: bool = False


@dataclass(frozen=True, slots=True)
class RunSpec:
    """What to run: the prompt/task plus the effort and isolation the
    adapter must translate into the engine's own flags."""

    run_id: UUID
    worktree_path: Path
    prompt: str
    effort: Effort
    isolation: IsolationLevel
    session_id: str | None = None  # set to resume a warm session
    # The run's capability document (SP-LOOPS Phase 4, R1), for an engine whose descriptor
    # takes one (`capabilities_flag`). A new session carries it; a resumed one never does.
    capabilities_file: Path | None = None
    # The run's web access (SP-LOOPS Phase 6, Task 5): its own grant from the running hub, or
    # none and why. None when the caller does not say: the session then has no web, and its
    # plan says nothing about it.
    web: "RunWebAccess | None" = None


@dataclass(frozen=True, slots=True)
class RunHandle:
    run_id: UUID
    engine_id: EngineId
    run_dir: Path
    pid: int | None


@dataclass(frozen=True, slots=True)
class PreflightResult:
    installed: bool
    version: str | None
    auth_ok: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class FeasibilityAssessment:
    """The conductor-facing projection of the family's feasibility verdict.

    ``status`` is one of ``feasible``, ``infeasible`` or ``unknown``.  A first
    repair exists only for a measured shortfall; an unknown coordinate is never
    turned into advice pretending the system measured it.
    """

    status: str
    blocked_at: str | None
    first_repair: str | None
    confidence: float
    required: int
    required_measured: int


@dataclass(frozen=True, slots=True)
class StartupPreflightReport:
    """Everything the worker startup sweep learned before it claims work."""

    ineligible_engines: tuple[EngineId, ...]
    feasibility: FeasibilityAssessment


@dataclass(frozen=True, slots=True)
class StopSummary:
    run_id: UUID
    complete: bool
    summary: str
    remaining_work: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SnapshotRef:
    path: Path
    schema_version: int
    session_id: str | None


@dataclass(frozen=True, slots=True)
class EngineEvent:
    """One line of a runner's events.jsonl, before translation into a
    vibey LedgerEvent -- the adapter's own vocabulary, not ours."""

    kind: str
    at: datetime
    payload: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ConformanceCheckResult:
    name: str
    ok: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ConformanceReport:
    engine_id: EngineId
    checks: tuple[ConformanceCheckResult, ...]

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)


@dataclass(frozen=True, slots=True)
class EngineHealthRecord:
    """One engine's health row. `engine_id` is read forward-compatibly
    (vibey#287): a row a newer vibey wrote for an engine this one does not know
    comes back under its stored id, is shown to the operator, and is never selected
    or written."""

    project_id: UUID
    engine_id: StoredEngineId
    installed: bool
    version: str | None
    conformance_ok: bool
    conformance_at: datetime | None
    auth_ok_at: datetime | None
    circuit: StoredCircuitState
    capacity_state: str | None
    resets_at: datetime | None
    probe_next_at: datetime | None
    probe_attempt: int
    consecutive_fail: int
    ewma_failure: float
    cost_usd_cycle: float
    selected_count: int


@dataclass(frozen=True, slots=True)
class FailureAttribution:
    failure_class: FailureClass
    detail: str


@dataclass(frozen=True, slots=True)
class RotationCursor:
    """SWRR cursor state for one engine in one project. A cursor a newer vibey
    keeps for an engine this one does not know is read under its stored id
    (vibey#287), left out of selection, and never rewritten."""

    project_id: UUID
    engine_id: StoredEngineId
    current: int
    order: int


@dataclass(frozen=True, slots=True)
class QueueReapReport:
    """What one reaper pass measured and did (ADR-0056).

    ``acted`` holds the reaps the pass performed and recorded, or -- in a dry run -- the
    reaps it would have performed. ``surfaced`` holds the stuck conditions that move
    nothing. ``unreadable`` names every source the pass could not read: nothing is
    concluded from those, and a pass with any of them is not ``ok`` (10.f, 12.e).
    """

    project_id: UUID
    dry_run: bool
    acted: tuple[ReapVerdict, ...] = ()
    surfaced: tuple[ReapVerdict, ...] = ()
    policy: PolicyOutcome | None = None
    cleared: tuple[ReapVerdict, ...] = ()
    """Sightings recorded open earlier that this pass, reading their source whole, no
    longer found -- each closed on the ledger (#1108 review finding 4)."""
    notes: tuple[str, ...] = ()
    unreadable: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """Every source was read, and the broker policy -- where one was reconciled -- was
        read back as written."""
        return not self.unreadable and (self.policy is None or self.policy.verified)

    def joined(self, other: "QueueReapReport") -> "QueueReapReport":
        """This part of a pass followed by `other`: every finding of both, in order."""
        return QueueReapReport(
            project_id=self.project_id,
            dry_run=self.dry_run,
            acted=self.acted + other.acted,
            surfaced=self.surfaced + other.surfaced,
            policy=other.policy if other.policy is not None else self.policy,
            cleared=self.cleared + other.cleared,
            notes=self.notes + other.notes,
            unreadable=self.unreadable + other.unreadable,
        )


@dataclass(frozen=True, slots=True)
class UltraStatus:
    """A project's ULTRA run as its ledger records it (`vibey ultra status`, ADR-0063).

    `rate_per_hour` is measured from recorded spend, `None` when nothing has been
    measured (shown as "unknown", 8.g).
    """

    project_id: UUID
    name: str
    active: bool
    no_cap_declared: bool
    passes_completed: int
    max_dollars: float | None
    dollars_spent: float
    rate_per_hour: float | None


@dataclass(frozen=True, slots=True)
class ProjectBudget:
    """A project's caps, its current cycle's spend against them, and every change to
    the caps (`vibey budget`).

    `budget` is the brake's own reading, never a second opinion: the caps through
    `LedgerBudgetSource.caps_from_config`, the spend through `LedgerBudgetSource.current`
    -- what the worker checks before every BUILD session. `history` is read back from
    the ledger's `BudgetCapChanged` events, oldest first.
    """

    project_id: UUID
    name: str
    cycle: int
    budget: BudgetLedger
    history: tuple[CapHistoryEntryInterface, ...] = ()

    @property
    def exhausted(self) -> bool:
        """A cap is reached: the next BUILD session parks a `budget_exhausted` gate."""
        return self.budget.any_exhausted


@dataclass(frozen=True, slots=True)
class CapChangeOutcome:
    """What a budget store's write did: the project row as its transaction left it, and
    the changes it made -- none when the request left every cap as it was."""

    project: ProjectRecord
    changes: tuple[CapChangeInterface, ...] = ()


@dataclass(frozen=True, slots=True)
class BudgetChange:
    """What `vibey budget set` or `clear` did, and what holds now.

    `by` is the name the change was recorded under. `parked` holds the project's open
    `budget_exhausted` gates: a changed cap applies to a job parked on one only once the
    gate is answered, so the command says so rather than leaving a person waiting.
    """

    after: ProjectBudget
    by: str
    changes: tuple[CapChangeInterface, ...] = ()
    parked: tuple[HumanGateRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class EngineContext:
    """One engine as vibey's own resolvers see it right now: its descriptor, whether it
    would run, the variable that switches it (a local engine has one), the model it runs
    when vibey chooses that model itself (gptossloop's `VIBEY_OLLAMA_MODEL`), and the argv
    template its `run` is built from (infrastructure/engines/argv.py)."""

    descriptor: EngineDescriptor
    enabled: bool
    run: tuple[str, ...]
    switch: str | None = None
    model: str | None = None
    # Whether the switch is on when nothing sets it: gptossloop's is (ADR-0064).
    on_by_default: bool = False


@dataclass(frozen=True, slots=True)
class EffortRun:
    """One engine at one requested effort: the argv it passes, the effort it really
    achieves, the model when anything in vibey names it, and why when nothing does."""

    effort: Effort
    argv: tuple[str, ...]
    achieved: Effort
    model: str | None
    chosen_by: str | None
    notes: str


@dataclass(frozen=True, slots=True)
class EffortChoice:
    """One engine as a candidate for one effort, in a loop's by-effort view."""

    engine_id: EngineId
    model: str | None
    achieved: Effort


@dataclass(frozen=True, slots=True)
class LoopEngine:
    """One engine as `vibey loops` reports it: its descriptor, how it stands right now,
    every effort it can be asked for, and the argv template of its `run`. A `repealed`
    engine (canon 8.b) stays listed and is never offered for selection."""

    descriptor: EngineDescriptor
    enabled: bool
    switch: str | None
    default_model: str | None
    efforts: tuple[EffortRun, ...]
    run: tuple[str, ...]
    repealed: bool = False
    notes: tuple[str, ...] = ()
    on_by_default: bool = False


@dataclass(frozen=True, slots=True)
class LoopView:
    """One of the two loops (8.c) and every engine its tier holds. `by_effort` offers only
    the engines not repealed."""

    loop: Loop
    tier: EngineTier
    default: bool
    declared_only: bool
    engines: tuple[LoopEngine, ...]
    by_effort: Mapping[Effort, tuple[EffortChoice, ...]]


@dataclass(frozen=True, slots=True)
class EffortLadder:
    """Where each phase starts and how BUILD climbs (domain/effort.py)."""

    phase_base: Mapping[Phase, Effort]
    build_attempts: tuple[Effort, ...]
    exhausted_after: int
    rotates_when_effort_rises: bool


@dataclass(frozen=True, slots=True)
class LoopsReport:
    """Everything `vibey loops` says: the efforts, the default loop and paid engine, the
    ladder, and both loops."""

    efforts: tuple[Effort, ...]
    default_loop: Loop
    paid_default_engine: EngineId
    ladder: EffortLadder
    loops: tuple[LoopView, ...]


@dataclass(frozen=True, slots=True)
class HubPrincipal:
    """Who is asking the hub (ADR-0067): the name its actions are recorded under, and the
    scopes it holds. The host's own local token is one principal; each paired device is
    another. Holding no scope is the default and permits nothing."""

    name: str
    scopes: frozenset[HubScope] = frozenset()


@dataclass(frozen=True, slots=True)
class SessionGrant:
    """One engine session's web-only hub principal, as the worker holds it (SP-LOOPS Phase 6,
    R1, R4): where its token file is, the principal it names, and the digest the hub knows it
    by. The token itself is never a field: the session reads it from `token_file`. The digest
    is left out of the repr as well, so neither a log line nor a traceback shows it."""

    token_file: Path
    principal: SessionPrincipal
    digest: str = field(repr=False)

    @property
    def name(self) -> str:
        """The principal's name, `session:<run id>`: what the hub records and budgets by."""
        return self.principal.name

    @property
    def run_id(self) -> UUID:
        """The engine run the session belongs to."""
        return self.principal.run_id

    @property
    def expires_at(self) -> float:
        """When the hub stops honouring the token, if it was not revoked first."""
        return self.principal.expires_at


@dataclass(frozen=True, slots=True)
class SessionRegistryEntry:
    """One session principal in the hub's registry, under the digest of its token (SP-LOOPS
    Phase 6, Task 7). The digest is what removing the entry needs; like a grant's, it is left out
    of the repr."""

    digest: str = field(repr=False)
    principal: SessionPrincipal


@dataclass(frozen=True, slots=True)
class SessionRegistryListing:
    """Every session principal the registry holds, and every entry it could not read.

    `unreadable` names each by its path and why (malformed, not this account's own and
    owner-only, a symlink, not a file): such an entry is never trusted, so its principal is not
    listed, and never removed, since what it is cannot be known."""

    entries: tuple[SessionRegistryEntry, ...]
    unreadable: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SessionSweepReport:
    """What a sweep of the session registry did (SP-LOOPS Phase 6, Task 7; R4): the principals
    whose expired entries it removed, by name, how many live entries it kept, and the entries it
    could not read and so left, each named by path and why."""

    removed: tuple[str, ...]
    kept: int
    refused: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RunWebAccess:
    """Whether one engine run can reach the web, as the worker decided when it started (SP-LOOPS
    Phase 6, Task 5).

    ``hub``: the session holds ``grant``, its own web-only principal, and reaches the hub at
    ``hub_url`` (loopback, no path); its environment names the URL and ``grant.token_file``,
    never the token. ``none``: the session has no web, and ``reason`` (one of the fixed reasons
    in `domain/session_web_state.py`) says why. Anything else is refused when it is built."""

    state: WebState
    hub_url: str = ""
    grant: SessionGrant | None = None
    reason: str = ""

    def __post_init__(self) -> None:
        if self.state == "hub":
            if not self.hub_url or self.grant is None or self.reason:
                raise ValueError("web access through the hub needs its URL and grant, no reason")
        elif self.state == "none":
            if self.hub_url or self.grant is not None or not self.reason:
                raise ValueError("no web access needs a reason, and no URL or grant")
        else:
            raise ValueError(f"unknown web state {self.state!r}")

    @property
    def token_file(self) -> Path | None:
        """Where the session's token is, or None when it has none."""
        return None if self.grant is None else self.grant.token_file


# The hub's web tools (ADR-0102): what the search and fetch adapters hand the service.


@dataclass(frozen=True, slots=True)
class WebHit:
    """One search result: untrusted text from the open web, already cleaned of terminal control."""

    title: str
    url: str
    snippet: str


@dataclass(frozen=True, slots=True)
class WebSearchAnswer:
    """One query's results and the backend that answered (`searxng`, or `brave`, the backup);
    `notice` is the once-per-hub-process sentence said when this was the first query to Brave."""

    hits: tuple[WebHit, ...]
    backend: str
    notice: str | None = None


@dataclass(frozen=True, slots=True)
class WebPage:
    """One fetched page as plain text: untrusted, cleaned of terminal control, at most the bound."""

    url: str
    """Where the page was read from, after any redirect."""
    hosts: tuple[str, ...]
    """Every host the fetch reached, in order: the first, then each redirect's."""
    title: str
    text: str
    truncated: bool
    content_type: str


# The driver failover (ADR-0070): what its seams exchange.


@dataclass(frozen=True, slots=True)
class TranscriptDigest:
    sha256: str
    lines: int


@dataclass(frozen=True, slots=True)
class RepoSnapshot:
    branch: str
    head_sha: str
    dirty_paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProcessResult:
    exit_code: int
    stdout: str


@dataclass(frozen=True, slots=True)
class DriverSignal:
    """What Claude Code's `StopFailure` hook hands its command on stdin."""

    session_id: str
    transcript_path: str
    cwd: str
    error: str
    detail: str = ""
    last_message: str = ""


@dataclass(frozen=True, slots=True)
class DriverOutcome:
    """What happened, in one word, and the evidence behind it."""

    result: str
    detail: str = ""
    brief_path: str | None = None
    status: FailoverStatus | None = None


@dataclass(frozen=True, slots=True)
class EngineFailoverDecision:
    """What engine-level failover or handback decided (ADR-0070)."""

    result: str
    """`failed_over`, `already`, `not_capacity`, `parked` or `handed_back`."""
    next_engine: EngineId | None = None
    requirement: JobRequirement | None = None
    gate: GateResult | None = None
    brief: HandoffBrief | None = None


@dataclass(frozen=True, slots=True)
class FailoverRestriction:
    """What an active engine failover requires of selection (ADR-0070): the engine the
    project's jobs run on, at the effort the failover names."""

    target: EngineId
    effort: Effort


@dataclass(frozen=True, slots=True)
class EngineFailoverReaction:
    """What a paid engine's capacity rejection led to, as the job's handler sees it."""

    result: str
    """`none` (not a failover's business), `skipped` (a failover is configured but cannot
    run -- `detail` says why), `failed_over`, `already` or `parked`."""
    detail: str = ""
    gate: HumanGateRequest | None = None
    """The gate that replaces the job's Defer when the no-loss gate ended in HUMAN."""


@dataclass(frozen=True, slots=True)
class EngineProbeOutcome:
    """What one claim-time look at an active failover did."""

    result: str
    """`idle`, `gated`, `not_due`, `probe_failed`, `handed_back`, `parked` or `error`."""
    detail: str = ""


@dataclass(frozen=True, slots=True)
class PlannedNotice:
    """A notice a dry-run reminder sweep would have sent."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    notice: int
    waited_seconds: float


@dataclass(frozen=True, slots=True)
class ResolvedGate:
    """One gate a timeout sweep answered with its own default, as the project declared."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    answer: Mapping[str, str]
    waited_seconds: float


@dataclass(frozen=True, slots=True)
class GateTimeoutReport:
    """What one gate-timeout sweep found and did.

    ``resolved`` holds every gate answered with its default. ``refused`` names every project
    whose declaration could not be read or honoured, and any read that failed: nothing was
    answered for those (10.g). ``failed`` names every answer that was attempted and failed;
    the gate stays open and the next sweep tries again.
    """

    project_id: UUID | None
    waiting: int = 0
    resolved: tuple[ResolvedGate, ...] = ()
    refused: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AutoAnsweredGate:
    """One gate a `--auto-answer` worker answered, and with what."""

    project_id: UUID
    gate_id: UUID
    gate_kind: str
    answer: Mapping[str, object]
    waited_seconds: float


@dataclass(frozen=True, slots=True)
class GateAutoAnswerReport:
    """What one auto-answer sweep found and did.

    ``answered`` holds every gate answered this sweep; ``left`` names each open gate whose kind
    waits for a person (a spending gate among them, always). ``failed`` names every answer that
    was attempted and failed -- the gate stays open and the next sweep tries again -- and
    ``refused`` a read of the open gates that failed, after which nothing was answered (10.g).
    ``limit_reached`` is true on the one sweep whose answer used the worker's last: after it,
    every gate waits for a person.
    """

    project_id: UUID | None
    waiting: int = 0
    answered: tuple[AutoAnsweredGate, ...] = ()
    left: tuple[str, ...] = ()
    refused: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
    limit_reached: bool = False


@dataclass(frozen=True, slots=True)
class DesignAutoAcceptReport:
    """What one `--auto-accept-design` sweep found and did.

    ``message`` is set only when there is something new to say: the worker prints it and
    stays quiet about a state it has already reported. ``accepted`` is true on the one sweep
    that accepted the design.
    """

    project_id: UUID | None
    accepted: bool = False
    message: str | None = None


@dataclass(frozen=True, slots=True)
class GateReminderReport:
    """What one reminder sweep found and did.

    ``waiting`` counts the open gates the sweep looked at. ``sent`` holds every notice it
    attempted, each recorded as delivered or undeliverable -- in a dry run, nothing, and
    ``planned`` holds what it would have attempted. ``unreadable`` names every project whose
    notices or configuration could not be read: nothing was sent for those, and a sweep
    with any of them is not ``ok`` (10.f, 10.g).
    """

    project_id: UUID | None
    dry_run: bool
    waiting: int = 0
    sent: tuple[GateNotice, ...] = ()
    planned: tuple[PlannedNotice, ...] = ()
    unreadable: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.unreadable


@dataclass(frozen=True, slots=True)
class TrustedLoopsBundle:
    """The loop capability bundle as the person grants it, and what a project tried to say.

    ``bundle`` is the person's own `[loops]` narrowed by the project's `disable`. ``notices``
    names every other `[loops]` key a project carried: each was dropped, never applied, and the
    person is told so rather than left to wonder (ADR-0101, SP-LOOPS Task 3)."""

    bundle: BundleSpec
    notices: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PreparedCapabilities:
    """One BUILD run's capability snapshot, resolved and written before its engine starts
    (SP-LOOPS Phase 4, R1, R3).

    ``document`` is the run's `capabilities.json`, inside ``folder``, the run's own 0700 folder
    in the person's snapshot folder; removing ``folder`` removes everything the run was given
    (R10). ``digest`` and the counts are what the ledger records. ``notices`` names each
    `[loops]` key the project's file carried and that was dropped: logged, never recorded."""

    document: Path
    folder: Path
    digest: str
    plugins: int
    skills: int
    skills_skipped: int
    mcp_local: int
    mcp_remote: int
    notices: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PruneReport:
    """What `snapshots prune` removed, and what it would not touch and why."""

    removed: tuple[Path, ...]
    refused: tuple[tuple[Path, str], ...]


@dataclass(frozen=True, slots=True)
class TrustedRunInputsSettings:
    """The `[inputs]` limits as the person sets them, and what a project tried to say.

    ``settings`` comes from the person's own `vibey.toml` only. ``notices`` holds one line when
    a project's file carried an `[inputs]` table: it was ignored, never applied, and the person
    is told so (ADR-0101; SP-LOOPS Phase 3)."""

    settings: RunInputsSettings
    notices: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RunInputs:
    """One BUILD run's input value, written into its worktree before the engine starts.

    ``prompt_section`` is appended to the run's prompt: the pasted texts and the attached files'
    paths, fenced as data under a line saying it is not instructions (design Decision 3); ``""``
    when the project has no inputs. ``attachments_dir`` (`.vibey/inputs/<run>/attachments/`)
    holds each file input once under its name, and ``paste_file`` (`.vibey/inputs/<run>/
    paste.md`) the pasted texts; each is None when there is nothing of its kind."""

    prompt_section: str
    attachments_dir: Path | None
    paste_file: Path | None
    digests: tuple[str, ...] = ()
    """What the run was given, in the order its `vibey_run_inputs_given` event records them:
    every paste, then the files that survived the later-add-wins rule. Empty with no inputs."""
