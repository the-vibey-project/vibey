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
"""

from collections.abc import Callable, Mapping
from contextlib import suppress
from datetime import timedelta
from uuid import UUID, uuid4

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.loop_decision import LoopDecision
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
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
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_routed_record import LoopRoutedRecord
from vibey.domain.engine.models.paid_fallback_declaration import PaidFallbackDeclaration
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_routed import RunRouted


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
        self._pool = frozenset(adapters) if allow_list is None else frozenset(adapters) & allow_list
        self._local_engines = tuple(engine for engine in local_engines if engine in self._pool)
        self._pooled = {engine_id.value: engine_id for engine_id in self._pool}

    @property
    def pool(self) -> frozenset[EngineId]:
        """The configured adapters narrowed by the ``--engines`` allow-list."""
        return self._pool

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface:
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
        weighted = await self._selector.weighted_candidates(
            job.project_id,
            inputs.requirement,
            allow_list=self._pool,
            affinity_engine=inputs.affinity,
        )
        excluded: dict[Loop, str] = {}
        # Each UNROUTABLE excludes one more loop, and `choose` never returns an excluded
        # one, so this ends within three turns.
        while True:
            decision = self._loop_selector.choose(weighted, excluded=excluded)
            if decision is None:
                raise CapacityDeferred(
                    self._clock.now() + self._backoff, self._nothing_can_take(weighted, excluded)
                )
            loop = decision.loop_id.value
            routed = await self._routing.route(self._request(job, decision), wait=self._route_wait)
            if routed is None:
                seconds = f"{self._route_wait.total_seconds():g}s"
                raise self._saturated(f"no {loop} router answered within {seconds}")
            if routed.status is RouteStatus.DEAD_LETTERED:
                raise self._saturated(f"the {loop} router dead-lettered the route: {routed.reason}")
            if routed.status is RouteStatus.ROUTED:
                return await self._accept(job, decision, routed)
            excluded[decision.loop_id] = routed.reason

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
        self, job: JobRecord, decision: LoopDecision, routed: RunRouted
    ) -> EngineAdapterInterface:
        engine_id = self._pooled.get(routed.engine_id or "")
        if engine_id is None:
            raise CapacityDeferred(
                self._clock.now() + self._backoff,
                f"routed engine {routed.engine_id} has no configured adapter",
            )
        await self._health.record_selection(job.project_id, engine_id)
        if self._metrics is not None:
            with suppress(Exception):
                self._metrics.record_engine_selection(job.project_id, engine_id)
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
