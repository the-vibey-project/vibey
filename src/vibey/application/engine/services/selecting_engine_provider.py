# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from contextlib import suppress
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.application.engine.models.selection_inputs import SelectionInputs
from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.application.engine.services.engine_selection import EngineSelection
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
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.loop_selector_interface import (
    LoopSelectorInterface,
)
from vibey.application.engine.services.interfaces.phase_ledger_interface import (
    PhaseLedgerInterface,
)
from vibey.application.engine.services.interfaces.selecting_engine_provider_interface import (
    SelectingEngineProviderInterface,
)
from vibey.application.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)
from vibey.domain.engine.models.dispatch_mode import DispatchMode
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.models.paid_fallback_declaration import PaidFallbackDeclaration
from vibey.domain.engine.models.selection import Selection
from vibey.domain.engine.models.slot_held import SlotHeld
from vibey.domain.engine.services.engine_dispatch_policy import EngineDispatchPolicy


class SelectingEngineProvider(SelectingEngineProviderInterface):
    """The production ``EngineProvider`` (``application/interfaces/engines.py``)."""

    def __init__(
        self,
        *,
        selector: EngineSelector,
        health: EngineHealthService,
        adapters: Mapping[EngineId, EngineAdapterInterface],
        jobs: JobRepositoryInterface,
        ledger: PhaseLedgerInterface,
        clock: ClockInterface,
        owner: str,
        allow_list: frozenset[EngineId] | None = None,
        backoff: timedelta = timedelta(minutes=5),
        local_engines: tuple[EngineId, ...] = (),
        metrics: TelemetryMetricsInterface | None = None,
        decisions: PhaseLedgerInterface | None = None,
        loop_selector: LoopSelectorInterface | None = None,
        auth_refresh_after: timedelta = EngineSelector.AUTH_TTL / 2,
        auth_recheck_every: timedelta = timedelta(minutes=15),
        dispatch: EngineDispatchServiceInterface | None = None,
        preflight_timeout: float = BoundedPreflight.DEFAULT_PREFLIGHT_TIMEOUT_SECONDS,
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
        self._ledger = ledger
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
        if (decisions is None) != (loop_selector is None):
            raise ValueError("decisions and loop_selector are given together or not at all")
        # Sub-doctrine 8.a: a paid choice that passed over a sovereign engine is declared,
        # with the reasons (ADR-0046 §2). None is today's selection, writing nothing.
        self._declaration: tuple[PhaseLedgerInterface, LoopSelectorInterface] | None = (
            (decisions, loop_selector)
            if decisions is not None and loop_selector is not None
            else None
        )

    @property
    def pool(self) -> frozenset[EngineId]:
        """The engines this worker can actually dispatch to: its configured
        adapters narrowed by the ``--engines`` allow-list. Handlers that
        have to apply a pool-shaped rule (``BuildVerifyHandler`` and the
        verify-independence waiver) read it from here, so there is one
        answer to "what engines does this worker have" rather than two."""
        return self._pool

    async def select_for(self, job: JobRecord) -> EngineAdapterInterface:
        if self._failover_prober is not None:
            # One cheap look at an active failover: probe the exhausted engine when a probe
            # is due and hand back on an ok probe. It never raises, so a probe that cannot
            # run never stops a job from being selected.
            await self._failover_prober.tick(job.project_id)
        inputs = EngineSelection.selection_inputs_for_job(job, pool=self._pool)
        for engine_id in self._local_engines:
            # A local engine's `doctor` is its readiness check: the server is up, the
            # model is pulled, and (for claudeloop-local) the model answers a tool
            # call. That is what makes it eligible, and it is refreshed here because
            # nothing else would -- the price ADR-0015 accepted for qwenloop, now paid
            # for every local engine the operator switched on (ADR-0038).
            preflight = await BoundedPreflight.bounded_preflight(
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
            engine_id, selection, weighted = await self._select(job, inputs)
        except NoEligibleEngine as exc:
            await self._record_selection(
                job, inputs, None, None, outcome="no_eligible_engine", detail=str(exc)
            )
            raise CapacityDeferred(self._clock.now() + self._backoff, str(exc)) from exc
        adapter = self._adapters.get(engine_id)
        if adapter is None:
            # Selected from health records but not configured in this worker
            # (e.g. an --engines allow-list narrower than the health table
            # should prevent this; defend anyway).
            detail = f"selected engine {engine_id.value} has no configured adapter"
            await self._record_selection(
                job, inputs, engine_id, selection, outcome="no_adapter", detail=detail
            )
            raise CapacityDeferred(self._clock.now() + self._backoff, detail)
        await self._health.record_selection(job.project_id, engine_id)
        await self._record_selection(
            job, inputs, engine_id, selection, outcome="selected", detail=None
        )
        if self._metrics is not None:
            with suppress(Exception):
                self._metrics.record_engine_selection(job.project_id, engine_id)
        await self._jobs.assign_engine(job.id, owner=self._owner, engine_id=engine_id)
        await self._declare_paid_fallback(job, inputs, adapter, weighted)
        return adapter

    async def _declare_paid_fallback(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        adapter: EngineAdapterInterface,
        weighted: WeightedCandidates | None,
    ) -> None:
        """One `PaidFallbackDeclared` event when a paid engine was chosen and the pool held a
        sovereign engine it passed over (vibey#591). `weighted` is what the choice was made
        from; None (a hybrid or failover-confined choice) reads the whole pool again.

        A failing append propagates: the engine is assigned already, so a replay selects
        and declares again, and the append-only ledger keeps both.
        """
        if self._declaration is None or adapter.descriptor.tier is not EngineTier.PAID:
            return
        decisions, loop_selector = self._declaration
        if weighted is None:
            weighted = await self._selector.weighted_candidates(
                job.project_id,
                inputs.requirement,
                allow_list=self._pool,
                affinity_engine=inputs.affinity,
            )
        passed_over = loop_selector.sovereign_exclusions(weighted)
        if not passed_over:
            return
        declaration = PaidFallbackDeclaration(
            engine_id=adapter.descriptor.engine_id.value,
            invocation="subprocess",
            sovereign=passed_over,
        )
        await decisions.append_event(
            job.project_id,
            job.cycle,
            job.id,
            EventKind.PAID_FALLBACK_DECLARED,
            declaration.to_payload(),
        )

    async def _record_selection(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        winner: EngineId | None,
        selection: Selection | None,
        *,
        outcome: str,
        detail: str | None,
    ) -> None:
        """Ledger the decision as ``EngineSelected`` (7.c).

        ``candidates`` are the round SWRR ran over -- the preferred tier, or on the hybrid
        path the dispatcher's planned set -- with ``current`` as it stood after the round. A
        job held for a local slot, or one that lost the race for the day's last overflow,
        selected nothing and records nothing here. A replay after a crash writes a second
        event for the same job and ``attempt``. No capacity field ever enters the payload.
        """
        requirement = inputs.requirement
        await self._ledger.append_event(
            job.project_id,
            job.cycle,
            job.id,
            EventKind.ENGINE_SELECTED,
            {
                "outcome": outcome,
                "winner": None if winner is None else winner.value,
                "attempt": job.attempts,
                "effort": requirement.effort.name,
                "excluded": sorted(e.value for e in requirement.excluded),
                "affinity": None if inputs.affinity is None else inputs.affinity.value,
                "independence_waived": inputs.independence_waived,
                "pool": sorted(e.value for e in self._pool),
                "candidates": [
                    {
                        "engine_id": c.engine_id.value,
                        "tier": c.tier.value,
                        "base_weight": c.base_weight,
                        "health_factor": c.health_factor,
                        "fidelity_factor": c.fidelity_factor,
                        "cost_factor": c.cost_factor,
                        "affinity_factor": c.affinity_factor,
                        "effective_weight": c.effective_weight,
                        "current": c.current,
                        "order": c.order,
                    }
                    for c in (() if selection is None else selection.candidates)
                ],
                "detail": detail,
            },
        )

    async def _select(
        self, job: JobRecord, inputs: SelectionInputs
    ) -> tuple[EngineId, Selection | None, WeightedCandidates | None]:
        """The engine this job runs on, the round SWRR ran over, and the whole pool's
        candidates it came from when one read weighed them all.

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
    ) -> tuple[EngineId, Selection | None, WeightedCandidates | None]:
        if self._dispatch is not None:
            policy = await self._dispatch.policy(job.project_id)
            if policy.mode is DispatchMode.HYBRID:
                engine_id, selection = await self._select_hybrid(
                    job, inputs, self._dispatch, policy, allow_list
                )
                return engine_id, selection, None
        if self._declaration is None or allow_list != self._pool:
            engine_id, selection = await self._selector.select_engine(
                job.project_id,
                inputs.requirement,
                allow_list=allow_list,
                affinity_engine=inputs.affinity,
            )
            return engine_id, selection, None
        weighted = await self._selector.weighted_candidates(
            job.project_id,
            inputs.requirement,
            allow_list=allow_list,
            affinity_engine=inputs.affinity,
        )
        engine_id, selection = await self._selector.select_from(weighted)
        return engine_id, selection, weighted

    async def _select_hybrid(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        dispatch: EngineDispatchServiceInterface,
        policy: EngineDispatchPolicy,
        allow_list: frozenset[EngineId],
    ) -> tuple[EngineId, Selection | None]:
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
        return chosen.engine_id, chosen.selection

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
            preflight = await BoundedPreflight.bounded_preflight(
                self._adapters[engine_id], timeout=self._preflight_timeout
            )
            await self._health.record_preflight(project_id, engine_id, preflight)
