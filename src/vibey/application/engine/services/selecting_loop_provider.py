# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The service-mode BUILD engine provider (ADR-0046 §2-§3): both rotation layers on the bus.

``select_for`` makes the outer decision (``LoopSelector``: sovereignloop first), publishes a
``RouteRequest`` to the chosen loop and awaits its ``RunRouted``; the loop runs its own inner
round robin and residency and answers with the adapter, seat and model. The provider records
the selection, assigns the routed engine, writes ``LoopRouted`` -- and
``PaidFallbackDeclared`` when paidloop took a job a sovereign engine of the pool could not --
and returns an adapter bound to the routed engine before ``start`` (§3, steps 1-4).

- UNROUTABLE is a routing fact, not a capacity state: the outer layer decides again with that
  loop excluded, for this selection only (§5).
- No answer within ``route_wait``, or a dead-lettered route, is queue saturation: the job
  defers with ``capacity=False`` and is never handed to paid (busy is not "cannot carry",
  sub-doctrine 8.a).
- The loop never reads health, and no capacity state crosses the wire (§2).
- What the in-process provider honours, this one honours too: ageing logins are rechecked,
  an active engine failover (ADR-0070) confines the route to its target and falls back when
  the target cannot take the job, hybrid dispatch (ADR-0079) picks the one engine the route
  may name, and each decision is ledgered as ``EngineSelected``.
"""

from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.loop_decision import LoopDecision
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.models.no_usable_engine import NoUsableEngine
from vibey.application.engine.models.selection_inputs import SelectionInputs
from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.engine_selection_recorder import EngineSelectionRecorder
from vibey.application.engine.services.engine_selector import EngineSelector
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.engine_dispatch_service_interface import (
    EngineDispatchServiceInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_guard_interface import (
    EngineFailoverGuardInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_prober_interface import (
    EngineFailoverProberInterface,
)
from vibey.application.engine.services.interfaces.engine_health_service_interface import (
    EngineHealthServiceInterface,
)
from vibey.application.engine.services.interfaces.engine_selector_interface import (
    EngineSelectorInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.loop_routing_port_interface import (
    LoopRoutingPortInterface,
)
from vibey.application.engine.services.interfaces.loop_selector_interface import (
    LoopSelectorInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import (
    PhaseLedgerInterface,
)
from vibey.application.engine.services.interfaces.routed_adapter_binder_interface import (
    RoutedAdapterBinderInterface,
)
from vibey.application.engine.services.interfaces.selecting_loop_provider_interface import (
    SelectingLoopProviderInterface,
)
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.application.engine.services.login_refresher import LoginRefresher
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_routed_record import LoopRoutedRecord
from vibey.domain.engine.models.paid_fallback_declaration import PaidFallbackDeclaration
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.slot_held import SlotHeld
from vibey.domain.engine.services.engine_dispatch_policy import EngineDispatchPolicy
from vibey.domain.engine.services.loop_membership import LoopMembership


class SelectingLoopProvider(SelectingLoopProviderInterface):
    """The service-mode ``EngineProvider``."""

    def __init__(
        self,
        *,
        selector: EngineSelectorInterface,
        loop_selector: LoopSelectorInterface,
        routing: LoopRoutingPortInterface,
        binder: RoutedAdapterBinderInterface,
        health: EngineHealthServiceInterface,
        adapters: Mapping[EngineId, EngineAdapterInterface],
        jobs: JobRepositoryInterface,
        decisions: PhaseLedgerInterface,
        clock: ClockInterface,
        owner: str,
        allow_list: frozenset[EngineId] | None = None,
        backoff: timedelta = timedelta(minutes=5),
        route_wait: timedelta = timedelta(seconds=30),
        local_engines: tuple[EngineId, ...] = (),
        metrics: TelemetryMetricsInterface | None = None,
        route_ids: Callable[[], UUID] = uuid4,
        preflight_timeout: float = BoundedPreflight.DEFAULT_PREFLIGHT_TIMEOUT_SECONDS,
        auth_refresh_after: timedelta = EngineSelector.AUTH_TTL / 2,
        auth_recheck_every: timedelta = timedelta(minutes=15),
        dispatch: EngineDispatchServiceInterface | None = None,
        failover: EngineFailoverGuardInterface | None = None,
        failover_prober: EngineFailoverProberInterface | None = None,
        standby: frozenset[EngineId] = frozenset(),
    ) -> None:
        self._selector = selector
        self._loop_selector = loop_selector
        self._routing = routing
        self._binder = binder
        self._health = health
        self._adapters = adapters
        self._jobs = jobs
        self._decisions = decisions
        self._clock = clock
        self._owner = owner
        self._backoff = backoff
        self._route_wait = route_wait
        self._metrics = metrics
        self._route_ids = route_ids
        self._preflight_timeout = preflight_timeout
        reachable = frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list
        # As in `SelectingEngineProvider`: only a declared failover reaches a standby engine.
        self._pool = reachable - standby
        self._reachable = reachable
        self._standby = reachable & standby
        self._local_engines = tuple(engine for engine in local_engines if engine in reachable)
        self._pooled = {engine_id.value: engine_id for engine_id in reachable}
        # None for any of these three is selection without that feature.
        self._dispatch = dispatch
        self._membership = LoopMembership()
        self._failover = failover
        self._failover_prober = failover_prober
        self._logins = LoginRefresher(
            health=health,
            adapters=adapters,
            pool=reachable,
            local_engines=self._local_engines,
            clock=clock,
            refresh_after=auth_refresh_after,
            recheck_every=auth_recheck_every,
            preflight_timeout=preflight_timeout,
        )
        self._recorder = EngineSelectionRecorder(ledger=decisions, pool=self._pool)

    @property
    def pool(self) -> frozenset[EngineId]:
        """The configured adapters narrowed by the ``--engines`` allow-list."""
        return self._pool

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface:
        if self._failover_prober is not None:
            # Probe the exhausted engine when one is due; it never raises.
            await self._failover_prober.tick(job.project_id)
        inputs = EngineSelection.selection_inputs_for_job(job, pool=self._pool)
        for engine_id in self._local_engines:
            # A local engine's `doctor` is its readiness check, and nothing else records
            # its health (ADR-0038), exactly as the subprocess provider does.
            preflight = await BoundedPreflight.bounded_preflight(
                self._adapters[engine_id], timeout=self._preflight_timeout
            )
            await self._health.update_from_preflight(
                job.project_id,
                engine_id,
                preflight,
                conformance_ok=preflight.installed and preflight.auth_ok,
            )
        await self._logins.refresh(job.project_id)
        if self._failover is not None:
            restriction = await self._failover.restriction(job.project_id)
            if restriction is not None and restriction.target in self._reachable:
                confined = replace(
                    inputs,
                    requirement=replace(inputs.requirement, effort=restriction.effort),
                )
                chosen = await self._attempt(job, inputs, confined, frozenset({restriction.target}))
                if not isinstance(chosen, str):
                    return chosen
                # A failover never strands a project: normal rotation takes over.
        chosen = await self._attempt(job, inputs, inputs, self._pool)
        if isinstance(chosen, str):
            await self._recorder.record(
                job, inputs, None, (), outcome="no_eligible_engine", detail=chosen
            )
            raise CapacityDeferred(self._clock.now() + self._backoff, chosen)
        return chosen

    async def _attempt(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        narrowed: SelectionInputs,
        allow_list: frozenset[EngineId],
    ) -> EngineAdapterInterface | str:
        """Route `job` among `allow_list` under `narrowed`'s requirement, or say why no
        loop can take it. `inputs` are the job's own, which the ledger records."""
        weighted = await self._selector.weighted_candidates(
            job.project_id,
            narrowed.requirement,
            allow_list=allow_list,
            affinity_engine=narrowed.affinity,
        )
        hybrid = await self._hybrid(job)
        excluded: dict[Loop, str] = {}
        # Each UNROUTABLE excludes one more loop, and `choose` never returns an excluded
        # one, so this ends within three turns.
        while True:
            decision = self._loop_selector.choose(weighted, excluded=excluded)
            if decision is None:
                detail = self._nothing_can_take(weighted, excluded)
                if weighted.lasting and not excluded and allow_list == self._pool:
                    if self._standby:
                        names = ",".join(sorted(engine.value for engine in self._standby))
                        detail += f"; {names} is switched on but not chosen: name it with --engines"
                    self._logins.forget(job.project_id)
                    raise NoUsableEngine(detail)
                return detail
            overflow: object | None = None
            if hybrid is not None:
                decision, overflow = await self._dispatched(
                    job, narrowed, hybrid, weighted, allow_list, excluded
                )
            loop = decision.loop_id.value
            routed = await self._routing.route(self._request(job, decision), wait=self._route_wait)
            if routed is None:
                seconds = f"{self._route_wait.total_seconds():g}s"
                raise self._saturated(f"no {loop} router answered within {seconds}")
            if routed.status is RouteStatus.DEAD_LETTERED:
                raise self._saturated(f"the {loop} router dead-lettered the route: {routed.reason}")
            if routed.status is RouteStatus.ROUTED:
                if allow_list != self._pool:
                    decision = await self._over_the_pool(job, inputs, decision)
                return await self._accept(job, inputs, decision, routed, hybrid, overflow)
            excluded[decision.loop_id] = routed.reason

    async def _hybrid(
        self, job: JobRecord
    ) -> tuple[EngineDispatchServiceInterface, EngineDispatchPolicy] | None:
        """The dispatcher and the project's policy, or None unless it dispatches hybrid."""
        if self._dispatch is None:
            return None
        policy: EngineDispatchPolicy = await self._dispatch.policy(job.project_id)
        return (self._dispatch, policy) if policy.mode is DispatchMode.HYBRID else None

    async def _dispatched(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        hybrid: tuple[EngineDispatchServiceInterface, EngineDispatchPolicy],
        weighted: WeightedCandidates,
        allow_list: frozenset[EngineId],
        excluded: Mapping[Loop, str],
    ) -> tuple[LoopDecision, object | None]:
        """Hybrid dispatch (ADR-0079): the one engine the dispatcher plans, across both
        loops so that paid overflow can happen, is the only candidate the route names, and
        its loop takes the job. A held job raises."""
        dispatch, policy = hybrid
        load = await dispatch.load(job)
        by_loop = self._membership.split(weighted.candidates)
        unroutable = {c.engine_id for loop in excluded for c in by_loop[loop]}
        try:
            chosen = await self._selector.select_dispatched(
                job.project_id,
                inputs.requirement,
                policy=policy,
                load=load,
                allow_list=allow_list - unroutable,
                affinity_engine=inputs.affinity,
            )
        except SlotHeld as held:
            retry_at = await dispatch.hold(job, held.hold, policy)
            raise CapacityDeferred(retry_at, held.hold.detail) from held
        planned = tuple(c for c in weighted.candidates if c.engine_id == chosen.engine_id)
        loop_id = next(loop for loop, held_by in by_loop.items() if planned[0] in held_by)
        passed_over = self._loop_selector.sovereign_exclusions(weighted, excluded=excluded)
        return LoopDecision(loop_id, planned, passed_over), chosen.overflow

    async def _over_the_pool(
        self, job: JobRecord, inputs: SelectionInputs, decision: LoopDecision
    ) -> LoopDecision:
        """A confined choice declares what it passed over from the whole pool."""
        weighted = await self._selector.weighted_candidates(
            job.project_id,
            inputs.requirement,
            allow_list=self._pool,
            affinity_engine=inputs.affinity,
        )
        return replace(
            decision,
            sovereign_exclusions=self._loop_selector.sovereign_exclusions(weighted),
        )

    def _saturated(self, detail: str) -> EngineQueueSaturated:
        return EngineQueueSaturated(self._clock.now() + self._route_wait, detail)

    def _request(self, job: JobRecord, decision: LoopDecision) -> RouteRequest:
        return RouteRequest(
            route_id=self._route_ids(),
            loop_id=decision.loop_id,
            project_id=job.project_id,
            candidates=tuple(
                RouteCandidate(c.engine_id.value, c.effective_weight) for c in decision.candidates
            ),
            pin=None,
            model_pin=None,
            min_context=None,
            requested_at=self._clock.now(),
            caller=self._owner,
        )

    async def _accept(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        decision: LoopDecision,
        routed: RunRouted,
        hybrid: tuple[EngineDispatchServiceInterface, EngineDispatchPolicy] | None,
        overflow: object | None,
    ) -> EngineAdapterInterface:
        engine_id = self._pooled.get(routed.engine_id or "")
        if engine_id is None:
            detail = f"routed engine {routed.engine_id} has no configured adapter"
            await self._recorder.record(
                job, inputs, None, decision.candidates, outcome="no_adapter", detail=detail
            )
            raise CapacityDeferred(self._clock.now() + self._backoff, detail)
        if hybrid is not None and overflow is not None:
            # Only an engine the loop actually routed spends the day's overflow.
            dispatch, policy = hybrid
            if not await dispatch.reserve_overflow(job, engine_id, overflow, policy):
                raise CapacityDeferred(
                    self._clock.now() + timedelta(seconds=policy.slot_poll_seconds),
                    f"today's paid overflow cap of {policy.paid_daily_cap} was reached first",
                )
        await self._health.record_selection(job.project_id, engine_id)
        if self._metrics is not None:
            with suppress(Exception):
                self._metrics.record_engine_selection(job.project_id, engine_id)
        await self._recorder.record(
            job, inputs, engine_id, decision.candidates, outcome="selected", detail=None
        )
        await self._jobs.assign_engine(job.id, owner=self._owner, engine_id=engine_id)
        record = LoopRoutedRecord(
            route_id=routed.route_id,
            loop_id=decision.loop_id,
            engine_id=engine_id.value,
            seat=routed.seat or "",
            model=routed.model,
            switched=routed.switched,
            reason=routed.reason,
            route_ms=routed.route_ms,
            seat_depth=routed.seat_depth,
            seat_oldest_wait_seconds=routed.seat_oldest_wait_seconds,
        )
        await self._declare(job, EventKind.LOOP_ROUTED, record.to_payload())
        # As in subprocess mode (vibey#591): declared when a sovereign engine of the pool was
        # passed over. A paid-only pool is the declared default (ADR-0107), not a fallback.
        if decision.loop_id is Loop.PAIDLOOP and decision.sovereign_exclusions:
            declaration = PaidFallbackDeclaration(
                engine_id=engine_id.value,
                invocation="service",
                sovereign=decision.sovereign_exclusions,
            )
            await self._declare(job, EventKind.PAID_FALLBACK_DECLARED, declaration.to_payload())
        return self._binder.bind(routed, job=job)

    async def _declare(
        self, job: JobRecord, kind: EventKind, payload: Mapping[str, object]
    ) -> None:
        await self._decisions.append_event(job.project_id, job.cycle, job.id, kind, payload)

    @staticmethod
    def _nothing_can_take(weighted: WeightedCandidates, excluded: Mapping[Loop, str]) -> str:
        reasons = [
            f"{e.engine_id}: {e.reason.value}" + (f" ({e.detail})" if e.detail else "")
            for e in weighted.exclusions
        ]
        reasons += [f"{loop.value}: unroutable ({reason})" for loop, reason in excluded.items()]
        detail = "; ".join(reasons) or "no adapter in the pool has positive weight"
        return f"no loop can take this job: {detail}"
