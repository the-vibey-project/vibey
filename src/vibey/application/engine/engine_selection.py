# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Per-job engine selection: the first production caller of the rotation
stack (EngineSelector / EngineHealthService), invoked by the composition
root's BUILD factories at dispatch time -- rotation happens only at job
boundaries, never mid-turn (ADR-0007).

Three pieces:

- ``selection_inputs_for_job`` -- pure: derives the JobRequirement,
  forced-rotation exclusion, and WORK-retry affinity from the claimed job's
  own durable state (attempt number, ``assigned_engine`` from the previous
  attempt, the verify job's ``implementer_engine_id``).
- ``SelectingEngineProvider`` -- selects via SWRR, records the selection,
  and durably assigns the engine to the job; ``NoEligibleEngine`` becomes
  ``CapacityDeferred`` so an empty/unhealthy engine table defers the job
  instead of burning an attempt. With hybrid dispatch (ADR-0079) it may also
  hold a job for a local slot, or give it to a paid engine as overflow.
- ``SpendMeteringLedger`` -- wraps the BUILD ledger a job's handler writes
  through, forwards every event unchanged, and meters the spend by the one
  ledger spend rule, so what the engine cost is known when the job settles.
- ``RotationRecordingHandler`` -- wraps the constructed handler so the
  selected engine's health record sees the outcome: Success closes the
  circuit, a capacity Defer opens it (which is what makes the *next* claim
  rotate away automatically), an ENGINE-class Failure counts toward opening
  it, and whatever the meter saw is charged to the engine either way.
"""

import math
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from vibey.application.engine.bounded_preflight import (
    DEFAULT_PREFLIGHT_TIMEOUT_SECONDS,
    bounded_preflight,
)
from vibey.application.engine.dto import EngineEvent, JobRecord
from vibey.application.engine.engine_health_service import EngineHealthService
from vibey.application.engine.engine_selector import AUTH_TTL, EngineSelector
from vibey.application.engine.interfaces import (
    BuildLedger,
    Clock,
    EngineAdapter,
    EngineDispatchServiceInterface,
    JobHandler,
    SpendMeteringLedgerInterface,
    TelemetryMetrics,
)
from vibey.application.engine.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
    EngineFailoverGuardInterface,
    EngineFailoverProberInterface,
)
from vibey.application.engine.ports import JobRepository
from vibey.application.engine.worker import CapacityDeferred, Defer, Failure, Outcome, Park, Success
from vibey.domain.engine.capacity import (
    AuthenticationFailed,
    CapacityState,
    CreditsExhausted,
    WindowExhausted,
)
from vibey.domain.engine.effort import (
    BUILD_LADDER_EXHAUSTED,
    PHASE_BASE_EFFORT,
    Effort,
    effort_for_attempt,
    forces_rotation,
)
from vibey.domain.engine.engine import ENGINE_ID_PARSER, EngineId, JobRequirement
from vibey.domain.engine.engine_dispatch import DispatchMode, EngineDispatchPolicy, SlotHeld
from vibey.domain.engine.errors import EscalationExhausted, NoEligibleEngine
from vibey.domain.engine.interfaces.phase_timing_interface import LedgerSpendRuleInterface
from vibey.domain.engine.job import FailureClass
from vibey.domain.engine.phase import Phase
from vibey.domain.engine.phase_timing import LEDGER_SPEND_RULE


@dataclass(frozen=True, slots=True)
class SelectionInputs:
    requirement: JobRequirement
    affinity: EngineId | None
    independence_waived: bool = False
    """True when a ``build.verify`` job's implementer-exclusion was dropped
    because honoring it would have left the configured pool with nobody to
    review at all. The reviewing engine is then the implementer, and
    ``BuildVerifyHandler`` must say so on the ledger -- a non-independent
    diff review is allowed here, never hidden."""


def selection_inputs_for_job(
    job: JobRecord, *, pool: frozenset[EngineId] | None = None
) -> SelectionInputs:
    """Pure derivation of what this job's engine selection must honor.

    Module-level rather than a class (ADR-0016) because it is a pure
    function of one ``JobRecord`` with no collaborators and no state: a
    class would add a constructor and nothing else. It is deliberately the
    *only* definition of the verify-independence rule -- ``BuildVerifyHandler``
    asks it rather than re-deriving, because the two rules disagreeing is
    exactly what deadlocked a single-engine pool (selection produced an
    empty eligible set and deferred forever; the handler hard-failed).

    ``pool`` is the set of engines this worker can actually dispatch to --
    its configured adapters, narrowed by the ``--engines`` allow-list. It is
    configuration, never live health: basing the waiver on health would
    silently drop independence whenever the second engine happened to be
    circuit-open, which is a much worse trade. ``None`` means the pool is
    unknown to this caller, and independence then stays absolute.
    """
    excluded: set[EngineId] = set()
    affinity: EngineId | None = None
    independence_waived = False

    # A durable per-job exclusion list -- the wind-down follow-up's "must
    # not go back to the engine that wound down" constraint rides here.
    raw_excluded = job.requirement.get("excluded_engine_ids")
    if isinstance(raw_excluded, list | tuple):
        # An engine this worker cannot run is a vacuous exclusion. Keep the raw
        # requirement on the job; only dispatch inputs drop unknown ids.
        excluded.update(
            engine
            for entry in raw_excluded
            if (engine := ENGINE_ID_PARSER.known(str(entry))) is not None
        )

    if job.kind == "build.verify":
        # The diff review runs at LOW and must come from a different engine
        # than the implementer (phase-protocols.md 2.3).
        implementer = ENGINE_ID_PARSER.known(
            str(job.requirement.get("implementer_engine_id", "") or "")
        )
        if implementer is not None:
            # ...but independence is the default, not an absolute. A pool
            # that cannot supply a second reviewer gets a self-review that
            # says so, because the alternative measured on a one-engine
            # pool was worse in every way: the eligible set went empty,
            # NoEligibleEngine became a CapacityDeferred, and BUILD retried
            # forever with no park, no failure and nothing in the ledger.
            # Phrased as "would this exclusion empty the pool" rather than
            # "is the pool exactly one engine" so it also holds when a
            # durable excluded_engine_ids list has already taken the other
            # candidates -- a rule, not a special case (ADR-0018).
            remaining = None if pool is None else pool - excluded - {implementer}
            if remaining is None or remaining:
                excluded.add(implementer)
            else:
                independence_waived = True
        effort = Effort.LOW
    else:
        base = PHASE_BASE_EFFORT[Phase.BUILD]
        attempt = max(job.attempts, 1)
        try:
            effort = effort_for_attempt(base, attempt)
        except EscalationExhausted:
            # Selection must never raise here: the handler owns the
            # exhausted-ladder Park. Select as if HIGH so a needless
            # nack/crash can't preempt the human gate.
            effort = Effort.HIGH
        previous = ENGINE_ID_PARSER.known(job.assigned_engine or "")
        if attempt > 1 and previous is not None:
            previous_effort = effort_for_attempt(base, min(attempt - 1, BUILD_LADDER_EXHAUSTED))
            if forces_rotation(previous_effort, effort) and (
                # Tier crossing: the escalated attempt must rotate away -- when there is
                # somewhere to rotate to. On a pool with no other engine the exclusion
                # would empty the eligible set, NoEligibleEngine would become a
                # CapacityDeferred, and the job would be deferred every five minutes for
                # ever with no park, no failure and nothing on the ledger (a one-engine
                # sovereign pool did exactly that on its third attempt). It stays on the
                # only engine it has, as a same-tier retry does. An unknown pool keeps
                # the rotation absolute, as it does for verify independence.
                pool is None or bool(pool - excluded - {previous})
            ):
                excluded.add(previous)
            elif previous not in excluded:
                # Same-tier WORK retry: stickiness (affinity_factor 2.0).
                # An engine the requirement excludes never gets affinity.
                affinity = previous

    return SelectionInputs(
        requirement=JobRequirement(effort=effort, excluded=frozenset(excluded)),
        affinity=affinity,
        independence_waived=independence_waived,
    )


class SelectingEngineProvider:
    """The production ``EngineProvider`` (``application/interfaces/engines.py``)."""

    def __init__(
        self,
        *,
        selector: EngineSelector,
        health: EngineHealthService,
        adapters: Mapping[EngineId, EngineAdapter],
        jobs: JobRepository,
        clock: Clock,
        owner: str,
        allow_list: frozenset[EngineId] | None = None,
        backoff: timedelta = timedelta(minutes=5),
        local_engines: tuple[EngineId, ...] = (),
        metrics: TelemetryMetrics | None = None,
        auth_refresh_after: timedelta = AUTH_TTL / 2,
        auth_recheck_every: timedelta = timedelta(minutes=15),
        dispatch: EngineDispatchServiceInterface | None = None,
        preflight_timeout: float = DEFAULT_PREFLIGHT_TIMEOUT_SECONDS,
        failover: EngineFailoverGuardInterface | None = None,
        failover_prober: EngineFailoverProberInterface | None = None,
    ) -> None:
        self._preflight_timeout = preflight_timeout
        # Engine failover (ADR-0070). None for both is today's selection, unconditionally.
        self._failover = failover
        self._failover_prober = failover_prober
        self._selector = selector
        # Hybrid engine dispatch (ADR-0079). None is today's selection, unconditionally.
        self._dispatch = dispatch
        self._health = health
        self._adapters = adapters
        self._jobs = jobs
        self._clock = clock
        self._owner = owner
        self._backoff = backoff
        self._metrics = metrics
        self._pool = frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list
        # Local engines have no cron that records their health, so each selection
        # refreshes theirs first -- only for those this worker can dispatch to.
        self._local_engines = tuple(engine for engine in local_engines if engine in self._pool)
        # A paid engine's login is otherwise checked only at worker startup, and the
        # selector stops trusting it after AUTH_TTL -- so a worker up for a day stopped
        # selecting every paid engine and deferred engine work every five minutes,
        # forever, saying nothing. Selection rechecks a login past half its life, and an
        # engine whose check keeps failing is asked at most once per interval.
        self._auth_refresh_after = auth_refresh_after
        self._auth_recheck_every = auth_recheck_every
        self._auth_checked_at: dict[tuple[UUID, EngineId], datetime] = {}

    @property
    def pool(self) -> frozenset[EngineId]:
        """The engines this worker can actually dispatch to: its configured
        adapters narrowed by the ``--engines`` allow-list. Handlers that
        have to apply a pool-shaped rule (``BuildVerifyHandler`` and the
        verify-independence waiver) read it from here, so there is one
        answer to "what engines does this worker have" rather than two."""
        return self._pool

    async def select_for(self, job: JobRecord) -> EngineAdapter:
        if self._failover_prober is not None:
            # One cheap look at an active failover: probe the exhausted engine when a probe
            # is due and hand back on an ok probe. It never raises, so a probe that cannot
            # run never stops a job from being selected.
            await self._failover_prober.tick(job.project_id)
        inputs = selection_inputs_for_job(job, pool=self._pool)
        for engine_id in self._local_engines:
            # A local engine's `doctor` is its readiness check: the server is up, the
            # model is pulled, and (for claudeloop-local) the model answers a tool
            # call. That is what makes it eligible, and it is refreshed here because
            # nothing else would -- the price ADR-0015 accepted for qwenloop, now paid
            # for every local engine the operator switched on (ADR-0038).
            preflight = await bounded_preflight(
                self._adapters[engine_id], timeout=self._preflight_timeout
            )
            await self._health.update_from_preflight(
                job.project_id,
                engine_id,
                preflight,
                conformance_ok=preflight.installed and preflight.auth_ok,
            )
        await self._refresh_ageing_logins(job.project_id)
        try:
            engine_id = await self._select(job, inputs)
        except NoEligibleEngine as exc:
            raise CapacityDeferred(self._clock.now() + self._backoff, str(exc)) from exc
        adapter = self._adapters.get(engine_id)
        if adapter is None:
            # Selected from health records but not configured in this worker
            # (e.g. an --engines allow-list narrower than the health table
            # should prevent this; defend anyway).
            raise CapacityDeferred(
                self._clock.now() + self._backoff,
                f"selected engine {engine_id.value} has no configured adapter",
            )
        await self._health.record_selection(job.project_id, engine_id)
        if self._metrics is not None:
            with suppress(Exception):
                self._metrics.record_engine_selection(job.project_id, engine_id)
        await self._jobs.assign_engine(job.id, owner=self._owner, engine_id=engine_id)
        return adapter

    async def _select(self, job: JobRecord, inputs: SelectionInputs) -> EngineId:
        """The engine this job runs on.

        The pool, never None: the selector reads every health row the project has, and a
        row outlives the switch that created it. Offered an engine this worker has no
        adapter for -- a local engine switched off since, now *preferred* by tier -- it
        would defer the job forever.

        Without dispatch, or when it resolves to `singleton`, this is today's selection
        exactly. Under `hybrid` (ADR-0079) the selection may instead hold the job for a
        local slot -- a capacity defer that burns no attempt -- or take a paid engine as
        overflow, which counts only once the reservation against the daily cap is written.

        While an engine failover is active (ADR-0070) the choice is first confined to its
        target at its effort. If the target cannot take the job -- its circuit is open, or
        the job's own exclusions rule it out -- selection falls back to normal rotation: a
        failover never strands a project on "No engines meet requirements".
        """
        if self._failover is not None:
            restriction = await self._failover.restriction(job.project_id)
            if restriction is not None and restriction.target in self._pool:
                confined = replace(
                    inputs,
                    requirement=replace(inputs.requirement, effort=restriction.effort),
                )
                try:
                    return await self._choose(job, confined, frozenset({restriction.target}))
                except NoEligibleEngine:
                    pass
        return await self._choose(job, inputs, self._pool)

    async def _choose(
        self, job: JobRecord, inputs: SelectionInputs, allow_list: frozenset[EngineId]
    ) -> EngineId:
        if self._dispatch is not None:
            policy = await self._dispatch.policy(job.project_id)
            if policy.mode is DispatchMode.HYBRID:
                return await self._select_hybrid(job, inputs, self._dispatch, policy, allow_list)
        engine_id, _selection = await self._selector.select_engine(
            job.project_id,
            inputs.requirement,
            allow_list=allow_list,
            affinity_engine=inputs.affinity,
        )
        return engine_id

    async def _select_hybrid(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        dispatch: EngineDispatchServiceInterface,
        policy: EngineDispatchPolicy,
        allow_list: frozenset[EngineId],
    ) -> EngineId:
        load = await dispatch.load(job)
        try:
            chosen = await self._selector.select_dispatched(
                job.project_id,
                inputs.requirement,
                policy=policy,
                load=load,
                allow_list=allow_list,
                affinity_engine=inputs.affinity,
            )
        except SlotHeld as held:
            retry_at = await dispatch.hold(job, held.hold, policy)
            raise CapacityDeferred(retry_at, held.hold.detail) from held
        if chosen.overflow is not None and not await dispatch.reserve_overflow(
            job, chosen.engine_id, chosen.overflow, policy
        ):
            # Another worker took today's last overflow between this one's count and its
            # reservation. The cap holds; the job looks again for a local slot.
            raise CapacityDeferred(
                self._clock.now() + timedelta(seconds=policy.slot_poll_seconds),
                f"today's paid overflow cap of {policy.paid_daily_cap} was reached first",
            )
        return chosen.engine_id

    async def _refresh_ageing_logins(self, project_id: UUID) -> None:
        now = self._clock.now()
        for record in await self._health.list_for_project(project_id):
            engine_id = record.engine_id
            if (
                not isinstance(engine_id, EngineId)
                or engine_id not in self._pool
                or engine_id in self._local_engines
            ):
                continue
            if record.auth_ok_at is not None and now - record.auth_ok_at < self._auth_refresh_after:
                continue
            checked = self._auth_checked_at.get((project_id, engine_id))
            if checked is not None and now - checked < self._auth_recheck_every:
                continue
            self._auth_checked_at[(project_id, engine_id)] = now
            # record_preflight, not update_from_preflight: a login check refreshes the
            # login and never grants or revokes conformance, which is doctor's.
            preflight = await bounded_preflight(
                self._adapters[engine_id], timeout=self._preflight_timeout
            )
            await self._health.record_preflight(project_id, engine_id, preflight)


class SpendMeteringLedger:
    """A ``BuildLedger`` that meters the spend recorded through it.

    Declared by ``interfaces/ledger.py::SpendMeteringLedgerInterface``. Every
    event goes to the wrapped ledger first and unchanged; only once that write
    has returned is the event's spend -- by ``LedgerSpendRule``, the same rule
    the budget brake sums (ADR-0017) -- added to ``dollars``. So the meter
    never counts an event the ledger did not take, and it never keeps a
    second opinion of what a dollar is.

    Build one per job. ``dollars`` is then that job's engine session spend,
    which is what ``RotationRecordingHandler`` charges to the engine.
    """

    def __init__(
        self,
        inner: BuildLedger,
        *,
        spend_rule: LedgerSpendRuleInterface = LEDGER_SPEND_RULE,
        metrics: TelemetryMetrics | None = None,
    ) -> None:
        self._inner = inner
        self._spend_rule = spend_rule
        self._metrics = metrics
        self._dollars = 0.0

    @property
    def dollars(self) -> float:
        return self._dollars

    async def record(
        self,
        *,
        project_id: UUID,
        cycle: int,
        job_id: UUID,
        engine_id: EngineId | None,
        correlation_id: UUID,
        causation_id: UUID | None = None,
        event: EngineEvent,
    ) -> None:
        await self._inner.record(
            project_id=project_id,
            cycle=cycle,
            job_id=job_id,
            engine_id=engine_id,
            correlation_id=correlation_id,
            causation_id=causation_id,
            event=event,
        )
        spend = self._spend_rule.spend_of_payload(event.kind, event.payload)
        if spend is not None:
            self._dollars += spend.dollars
            if self._metrics is not None:
                with suppress(Exception):
                    self._metrics.record_cost_spend(
                        project_id,
                        cycle,
                        Phase.BUILD,
                        engine_id or "unknown",
                        spend.dollars,
                    )


def _capacity_state_from_defer(defer: Defer) -> CapacityState:
    """Map a capacity Defer's real state name onto a domain CapacityState.

    `None` (the runner did not carry a state) keeps the historical
    `WindowExhausted(resets_at=retry_at)` fallback — safe because the
    retry_at is still a real deadline. An explicit auth/forbidden state
    must never become WindowExhausted: waiting cannot fix a credential,
    and a timed probe would hand the same Forbidden loop back to the
    same engine after the window.
    """
    state = (defer.capacity_state or "").strip().lower().replace("_", "")
    if state in {"authfailed", "authenticationfailed", "forbidden", "403"}:
        return AuthenticationFailed(detail=defer.detail)
    if state in {"creditsexhausted", "402"}:
        return CreditsExhausted()
    return WindowExhausted(resets_at=defer.retry_at)


class RotationRecordingHandler:
    """Feeds the selected engine's outcome back into its health record.

    Success closes the circuit; a capacity Defer records a rejection whose
    probe deadline is the Defer's own retry_at (vibey's scheduling state,
    not a fabricated vendor payload) -- opening the circuit is what makes
    the next claim's selection rotate to a different engine. An ENGINE-class
    Failure is recorded as one, which opens the circuit at the failure
    policy's threshold; WORK and VIBEY failures are the code's or vibey's
    fault, never the engine's, and record nothing.

    With a ``meter`` -- the ``SpendMeteringLedger`` the inner handler writes
    through -- the job's spend is charged to the engine however the job
    ends, including when the handler raises: the money was spent either way.
    """

    def __init__(
        self,
        *,
        inner: JobHandler,
        health: EngineHealthService,
        project_id: UUID,
        engine_id: EngineId,
        meter: SpendMeteringLedgerInterface | None = None,
        failover: EngineFailoverCoordinatorInterface | None = None,
    ) -> None:
        self._inner = inner
        self._health = health
        self._project_id = project_id
        self._engine_id = engine_id
        self._meter = meter
        # Engine failover (ADR-0070). None is today's handling, unconditionally.
        self._failover = failover

    async def handle(self, job: JobRecord) -> Outcome:
        try:
            outcome = await self._inner.handle(job)
        finally:
            await self._charge_spend()
        if isinstance(outcome, Success):
            await self._health.record_success(self._project_id, self._engine_id)
        elif isinstance(outcome, Defer) and outcome.capacity:
            # Only capacity-classed Defers open the circuit. Caught live:
            # verify-repair waits are also Defers, and recording them as
            # rejections opened both engines' circuits and stalled the
            # project on "No engines meet requirements".
            #
            # The real capacity_state (when the runner carried it through)
            # wins over the WindowExhausted fallback: an auth_failed /
            # AuthenticationFailed rejection must open the circuit with
            # neither resets_at nor probe_next_at, so the next selection
            # rotates to a different engine instead of re-queuing the same
            # Forbidden loop. credits_exhausted maps to CreditsExhausted
            # (no resets_at — a credits balance has no clock); anything
            # else falls back to the pre-existing WindowExhausted(resets_at).
            capacity = _capacity_state_from_defer(outcome)
            await self._health.record_capacity_rejection(
                self._project_id, self._engine_id, capacity
            )
            if self._failover is not None:
                # After the circuit is open, so the project rotates whatever the failover
                # says. A failover that is recorded (or already active) leaves the Defer:
                # the next claim is confined to its target. One whose no-loss gate ended in
                # HUMAN is a gate, never a worker waiting on a person (CLAUDE.md).
                reaction = await self._failover.on_capacity_rejection(
                    job, engine_id=self._engine_id, capacity=capacity
                )
                if reaction.gate is not None:
                    return Park(reaction.gate)
        elif isinstance(outcome, Failure) and outcome.failure_class is FailureClass.ENGINE:
            await self._health.record_failure(self._project_id, self._engine_id)
        return outcome

    async def _charge_spend(self) -> None:
        """Charge the meter's total to the engine, if there is anything to
        charge. A total that is not a finite positive number is skipped
        rather than refused: this runs in a ``finally``, and raising here
        would replace the handler's own exception with a bookkeeping one."""
        if self._meter is None:
            return
        dollars = self._meter.dollars
        if math.isfinite(dollars) and dollars > 0:
            await self._health.record_spend(self._project_id, self._engine_id, dollars)
