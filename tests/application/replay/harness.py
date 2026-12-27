# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Delivering a job twice leaves the world as one delivery did (CLAUDE.md: "Every job is
idempotent under replay. Workers die; the lease expires and another worker picks it up").

A replay case builds a handler over persisted fakes (the ledger, the queue, whatever the
handler writes to) and a job that sits READY in the faithful ``FakeJobRepository``. The harness
leases it (``attempts`` becomes 1), delivers it, and captures a *content* snapshot of
everything the handler touched. A lease expiry is then simulated as the queue does it: the
lease lapses, ``reap`` requeues the row, the lease is taken again (``attempts`` becomes 2, and
the handlers that branch on ``job.attempts`` see it), and a NEW handler instance over the SAME
persisted fakes gets the REFRESHED row (``test_build_decompose_handler.py`` simulates a
redelivery the same way). The second snapshot must equal the first, field by field. A count
would pass a handler that rewrites a row with different content; content does not (SP2-A
Review Focus 1).

Helpers here are module functions and two value-type dataclasses; this is test support, not
production code, so ADR-0016's class rule does not apply.
"""

from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from tests.application.fakes import FakeJobRepository
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.park import Park
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_restatement import LedgerRestatement
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

Snapshot = Mapping[str, object]

LEASE = timedelta(minutes=5)

RESULT_KEYS_A_REDELIVERY_MAY_CHANGE = frozenset({"replayed", "run_id"})
"""Keys of a Success result that legitimately differ on a redelivery: ``replayed`` is the
decompose handler saying it found the committed fan-out, ``run_id`` is the id of the engine
session a redelivery runs again."""


@dataclass
class ReplayRig:
    """One case's world.

    ``jobs`` holds ``job`` READY; the harness leases it. ``handler`` takes the first delivery;
    ``redeliver()`` builds the instance that takes the second, over the same persisted fakes (a
    worker died and another picked the job up: only persisted state survives). ``snapshot()``
    reads that persisted state as comparable content and is called once after each delivery.
    ``prepare`` is setup that must precede the delivery (a human answering a gate); it runs
    once, before the first lease, and is not part of what is replayed.
    """

    handler: JobHandlerInterface
    job: JobRecord
    jobs: FakeJobRepository
    snapshot: Callable[[], Snapshot]
    redeliver: Callable[[], JobHandlerInterface]
    prepare: Callable[[], Awaitable[None]] | None = None


@dataclass(frozen=True)
class ReplayCase:
    """``kind`` names the handler module under ``src/vibey/application`` the case covers
    (``build_implement`` for ``build_implement_handler.py``); the census reads it. ``build``
    gets a scratch directory the case's fakes may write under."""

    name: str
    kind: str
    build: Callable[[Path], ReplayRig]


def event_content(event: EngineEvent) -> dict[str, object]:
    """An engine event as content. Nothing is dropped: ``at`` comes from the case's fixed
    clock, so it is a real field of the event, not a volatile one."""
    return {"kind": event.kind, "at": event.at, "payload": dict(event.payload)}


# What a redelivery leaves unchanged in the delivered job's OWN row: what the job IS, not where
# it is in its lease (attempts, state, owner, expiry, run_after and the stamps all legitimately
# move when a lease lapses and is retaken).
_IDENTITY_FIELDS = (
    "id",
    "project_id",
    "cycle",
    "phase",
    "kind",
    "priority",
    "work_item_id",
    "payload",
    "requirement",
    "idempotency_key",
    "max_attempts",
)


def jobs_content(jobs: FakeJobRepository, delivered: UUID) -> list[Mapping[str, object]]:
    """Every row the queue holds, with its dependencies, in a stable order. Rows the handler
    enqueued are compared in full (an idempotent enqueue returns the SAME row, so a new id or
    a changed field is a duplicate or a rewrite); only ``created_at`` and ``updated_at``,
    wall-clock stamps from ``datetime.now`` in the fake, are left out. The delivered job's
    own row is compared through ``_IDENTITY_FIELDS`` only."""
    rows: list[Mapping[str, object]] = []
    for job, dependencies in jobs.rows():
        if job.id == delivered:
            row: dict[str, Any] = {field: getattr(job, field) for field in _IDENTITY_FIELDS}
        else:
            row = {
                field: getattr(job, field)
                for field in job.__dataclass_fields__
                if field not in {"created_at", "updated_at"}
            }
        row["dependencies"] = tuple(dependencies)
        rows.append(row)
    return sorted(rows, key=lambda row: (str(row["kind"]), str(row["idempotency_key"])))


class Restatements:
    """What the real ledger would do with a handler fake's append (vibey#1887): the fake
    keeps its own content, and asks a contract-held ``InMemoryLedgerRepository`` whether
    the append adds a row or only restates one."""

    def __init__(self) -> None:
        self._repository = InMemoryLedgerRepository(None)

    @staticmethod
    def identified(kind: object, payload: Mapping[str, object]) -> bool:
        """True for an entry that names what it is about, which a redelivery may not repeat."""
        return (
            kind in set(EventKind)
            and LedgerRestatement().identity(
                EventKind(kind), payload, job_id=UUID(int=0), causation_id=None
            )
            is not None
        )

    async def admits(
        self,
        kind: object,
        payload: Mapping[str, object],
        *,
        project_id: UUID,
        cycle: int,
        job_id: UUID | None,
        causation_id: UUID | None = None,
    ) -> bool:
        if not self.identified(kind, payload):
            return True
        before = len(self._repository.events)
        await self._repository.append(
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=Phase.BUILD,
                kind=EventKind(kind),
                engine_id=None,
                job_id=job_id,
                causation_id=causation_id,
                correlation_id=UUID(int=0),
                provenance=Provenance.AGENT,
                produced_at=datetime(2026, 1, 1, tzinfo=UTC),
                payload=dict(payload),
                digest=Ledger.digest_event(payload),
            )
        )
        return len(self._repository.events) > before


class ContentLedger:
    """A ``BuildLedger`` that keeps every argument of every ``record`` call, split by delivery.

    ``after_delivery()`` closes one delivery's batch and returns what a redelivery is held
    to. The first delivery's batch is the reference:

    An entry that names what it is about (``LedgerRestatement``: an artifact, a finding, a
    decision, an assumption, a question) is recorded once per job, as the real ledger does,
    so a later batch that adds one at all is a difference.

    - ``own`` (no ``causation_id``: what the handler records on its own account) is the
      MULTISET of its entries, so a handler writing one entry twice in a single delivery shows.
    - ``runs`` is the engine-run events in order, with the run id and the time removed (the
      run id also appears in payload text, and a redelivery really does run the engine again,
      so a new id and new times are legitimate) and everything else kept.
    - ``unmatched`` is what a LATER batch adds that the first does not account for: an own
      entry that is new, different, or more frequent than in the first batch, or a run whose
      content differs from the first's. It is empty in the first snapshot.

    What a later batch is still allowed: the same own entries that name nothing, and the same
    run events again (the engine runs again, and both runs really happened; vibey#1887).
    """

    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []
        self._batches: list[list[dict[str, object]]] = []
        self._closed = 0
        self._restatements = Restatements()

    async def record(  # type: ignore[no-untyped-def]
        self, *, project_id, cycle, job_id, engine_id, correlation_id, event, causation_id=None
    ):
        if not await self._restatements.admits(
            event.kind,
            event.payload,
            project_id=project_id,
            cycle=cycle,
            job_id=job_id,
            causation_id=causation_id,
        ):
            return
        self.entries.append(
            {
                "project_id": project_id,
                "cycle": cycle,
                "job_id": job_id,
                "engine_id": engine_id,
                "correlation_id": correlation_id,
                "causation_id": causation_id,
                **event_content(event),
            }
        )

    @staticmethod
    def _run_content(entry: Mapping[str, object]) -> str:
        """A run-scoped entry without its run id (everywhere it appears) and its time."""
        run = str(entry["causation_id"])
        kept = {k: v for k, v in entry.items() if k not in {"causation_id", "at"}}
        return repr(kept).replace(run, "<run>")

    def after_delivery(self) -> dict[str, object]:
        self._batches.append(self.entries[self._closed :])
        self._closed = len(self.entries)
        first, later = self._batches[0], self._batches[1:]

        def own(batch: list[dict[str, object]]) -> Counter[str]:
            return Counter(repr(e) for e in batch if e["causation_id"] is None)

        def runs(batch: list[dict[str, object]]) -> list[str]:
            return [self._run_content(e) for e in batch if e["causation_id"] is not None]

        reference = own(first)
        anonymous = own(
            [e for e in first if not Restatements.identified(e["kind"], e["payload"])]  # type: ignore[arg-type]
        )
        unmatched: list[str] = []
        for batch in later:
            unmatched += sorted((own(batch) - anonymous).elements())
            if runs(batch) != runs(first):
                unmatched += runs(batch)
        return {
            "own": sorted(reference.items()),
            "runs": runs(first),
            "unmatched": unmatched,
        }


class EntryBatches:
    """The append-only record of a handler that is not a ``BuildLedger``, split by delivery.

    ``add`` takes one entry as content; ``after_delivery()`` closes the delivery's batch and
    returns what a redelivery is held to, by the same rule as ``ContentLedger`` (see #1887):
    the first batch is the reference (``own``: its entries as a MULTISET, so one written twice
    in a single delivery shows), and a later batch may only restate those entries that name
    nothing, no more often than the first wrote them. An entry that names what it is about is
    recorded once per job, so anything else a later batch adds (``unmatched``) is a
    difference. A subclass records one by asking ``self.restatements`` first.
    """

    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []
        self._batches: list[list[dict[str, object]]] = []
        self._closed = 0
        self.restatements = Restatements()
        self._identified: set[str] = set()

    def add(self, entry: Mapping[str, object], *, identified: bool = False) -> None:
        if identified:
            self._identified.add(repr(dict(entry)))
        self.entries.append(dict(entry))

    def after_delivery(self) -> dict[str, object]:
        self._batches.append(self.entries[self._closed :])
        self._closed = len(self.entries)
        first = Counter(repr(entry) for entry in self._batches[0])
        anonymous = Counter({k: n for k, n in first.items() if k not in self._identified})
        unmatched: list[str] = []
        for batch in self._batches[1:]:
            unmatched += sorted((Counter(repr(entry) for entry in batch) - anonymous).elements())
        return {"own": sorted(first.items()), "unmatched": unmatched}


class CallBatches:
    """An ORDERED call log (the fake adapter's own list, which appends on every call), split
    by delivery.

    The first delivery's calls, in order, are the reference, and every later delivery's calls
    must equal them exactly: a redelivery may run the graph again, but an extra step, a missing
    one, a different order, or a double call inside one delivery is a difference. A set would
    hide all four. ``expected_first`` pins the first delivery's calls as well (a double call
    that every delivery repeats equally is otherwise invisible to a comparison of deliveries
    with each other).
    """

    def __init__(
        self, calls: Callable[[], Sequence[object]], *, expected_first: Sequence[object] | None
    ) -> None:
        self._calls = calls
        self._expected = None if expected_first is None else [repr(c) for c in expected_first]
        self._batches: list[list[str]] = []
        self._closed = 0

    def skip_existing(self) -> None:
        """Leave out the calls made so far: setup (a person answering a gate runs the handler
        once to raise it), not a delivery."""
        self._closed = len(self._calls())

    def after_delivery(self) -> dict[str, object]:
        log = [repr(call) for call in self._calls()]
        self._batches.append(log[self._closed :])
        self._closed = len(log)
        first = self._batches[0]
        if len(self._batches) == 1 and self._expected is not None:
            assert first == self._expected, f"the first delivery made calls {first}"
        return {
            "first": first,
            "unmatched": [batch for batch in self._batches[1:] if batch != first],
        }


def outcome_content(outcome: Queue.Outcome) -> object:
    """The outcome as comparable content: its class, and for a Success its result without
    the keys a redelivery may legitimately change (``RESULT_KEYS_A_REDELIVERY_MAY_CHANGE``).
    Any other outcome is compared whole."""
    if isinstance(outcome, Success):
        kept = {
            key: value
            for key, value in outcome.result.items()
            if key not in RESULT_KEYS_A_REDELIVERY_MAY_CHANGE
        }
        return ("Success", kept)
    if isinstance(outcome, Park):
        # The request only. A handler that raises its own gate returns the new record in
        # `gate` so the worker announces it once; a redelivery that finds the gate already
        # open re-parks WITHOUT one ("an already-open gate from an earlier run is
        # deliberately not notified again", worker._raise_and_park). That difference is the
        # contract, not a drift. A DUPLICATED gate row is caught by the gate rows each gate
        # case puts in its snapshot.
        return ("Park", outcome.request)
    if isinstance(outcome, Defer):
        # When and why-class, not the prose: `detail` says what THIS delivery found, and a
        # redelivery that finds the repair its first delivery enqueued still in flight says
        # so ("repair in flight", not "repair enqueued") while deferring to the same time.
        return ("Defer", outcome.retry_at, outcome.capacity, outcome.capacity_state)
    if isinstance(outcome, Failure):
        return ("Failure", outcome)
    raise AssertionError(f"unknown outcome {outcome!r}")


def _is_empty(value: object) -> bool:
    if isinstance(value, Mapping):
        return all(_is_empty(item) for item in value.values())
    if isinstance(value, Sequence) and not isinstance(value, str | bytes):
        return all(_is_empty(item) for item in value)
    return not value


def _differences(first: Snapshot, second: Snapshot) -> list[str]:
    lines: list[str] = []
    for key in sorted(set(first) | set(second)):
        if first.get(key) != second.get(key):
            lines.append(f"  {key}:\n    once:  {first.get(key)!r}\n    twice: {second.get(key)!r}")
    return lines


async def _lease(jobs: FakeJobRepository, job: JobRecord, owner: str) -> JobRecord:
    return jobs.lease(job.id, owner=owner, lease=LEASE)


async def assert_replay_is_idempotent(case: ReplayCase, scratch: Path) -> None:
    """Lease and deliver, snapshot, let the lease lapse and be retaken (a new handler over the
    same persisted state, the refreshed row), deliver again, and demand equal snapshots."""
    rig = case.build(scratch)
    if rig.prepare is not None:
        await rig.prepare()

    first_job = await _lease(rig.jobs, rig.job, "worker-1")
    assert first_job.attempts == 1, "the first delivery is the job's first attempt"
    first_outcome = await rig.handler.handle(first_job)
    once = dict(rig.snapshot())
    assert not _is_empty(once), f"{case.name}: the first delivery left nothing to compare"

    rig.jobs.expire_lease(rig.job.id)
    assert await rig.jobs.reap() == 1, "the lapsed lease is requeued"
    rig.jobs.make_all_due()
    second_job = await _lease(rig.jobs, rig.job, "worker-2")
    assert second_job.attempts == 2, "a redelivery arrives with the attempt counted"
    second_outcome = await rig.redeliver().handle(second_job)
    twice = dict(rig.snapshot())

    for outcome in (first_outcome, second_outcome):
        if isinstance(outcome, Park) and outcome.gate is not None:
            assert "gates" in once, (
                f"{case.name}: the handler raised a gate itself, so the snapshot must hold the "
                "gate rows (a Park is compared by its request, which cannot show a duplicate gate)"
            )

    differences = _differences(once, twice)
    assert not differences, (
        f"{case.name}: a redelivery changed what one delivery left behind:\n"
        + "\n".join(differences)
    )
    assert outcome_content(first_outcome) == outcome_content(second_outcome), (
        f"{case.name}: the first delivery answered {first_outcome!r}, the second {second_outcome!r}"
    )


__all__ = [
    "CallBatches",
    "ContentLedger",
    "EntryBatches",
    "ReplayCase",
    "ReplayRig",
    "Restatements",
    "assert_replay_is_idempotent",
    "event_content",
    "jobs_content",
    "outcome_content",
]
