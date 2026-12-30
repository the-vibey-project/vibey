# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Engine selector: the first production caller of domain/rotation.select().

Combines engine health records, rotation cursor state, and job requirements
to select the next engine using SWRR. Updates the rotation cursor atomically.

Tiers come first: the eligible engines of the most-preferred tier (LOCAL before
PAID, sub-doctrine 8.a) are the only ones offered to SWRR, so a paid engine is
the fallback when no local engine can take the job (ADR-0038).

`select_dispatched` runs the same candidates through a hybrid dispatch plan
(`domain/engine_dispatch.py`, ADR-0079): local slots first, and a paid engine as
overflow only when every eligible local slot is occupied and the job has waited.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
from vibey.application.engine.services.interfaces.engine_health_service_interface import (
    EngineHealthServiceInterface,
)
from vibey.application.engine.services.interfaces.engine_selector_interface import (
    EngineSelectorInterface,
)
from vibey.application.engine.services.interfaces.evidence_weights_deriver_interface import (
    EvidenceWeightsDeriverInterface,
)
from vibey.application.engine.services.interfaces.rotation_cursor_repository_interface import (
    RotationCursorRepositoryInterface,
)
from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.dispatch_load import DispatchLoad
from vibey.domain.engine.models.dispatched_selection import DispatchedSelection
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_runtime import EngineRuntime
from vibey.domain.engine.models.exclusion_reason import ExclusionReason
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.models.selection import Selection
from vibey.domain.engine.models.slot_held import SlotHeld
from vibey.domain.engine.models.slot_hold import SlotHold
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.engine_dispatch import EngineDispatch
from vibey.domain.engine.services.engine_dispatch_policy import EngineDispatchPolicy
from vibey.domain.engine.services.interfaces.engine_dispatcher_interface import (
    EngineDispatcherInterface,
)
from vibey.domain.engine.services.rotation import Rotation


class EngineSelector(EngineSelectorInterface):
    """Selects engines using SWRR over eligible, healthy engines.

    Declared by `interfaces/engines.py::EngineSelectorInterface`, and it takes
    `EngineHealthServiceInterface` rather than the concrete service so a test
    substitutes the health seam instead of patching an import (ADR-0016). Both
    seams are declared in the port-family module `interfaces/engines.py`; the
    reason that package keeps the family-grouped form is written there.
    """

    AUTH_TTL = timedelta(hours=24)

    def __init__(
        self,
        health_service: EngineHealthServiceInterface,
        cursor_repository: RotationCursorRepositoryInterface,
        descriptors: dict[EngineId, EngineDescriptor],
        dispatcher: EngineDispatcherInterface = EngineDispatch.engine_dispatcher(),
        evidence: EvidenceWeightsDeriverInterface | None = None,
    ) -> None:
        self._health_service = health_service
        self._cursor_repository = cursor_repository
        self._descriptors = descriptors
        self._dispatcher = dispatcher
        # 8.g: measured runs multiply each candidate's weight; None weighs all alike.
        self._evidence = evidence

    def _circuit_state(self, record: EngineHealthRecord, *, now: datetime) -> CircuitState | None:
        """The stored circuit, half-opened once its probe time has arrived; None
        for a circuit state a newer vibey added (vibey#287).

        None means "not selectable here": this selector cannot tell whether a
        circuit state it does not know admits a run, and selecting an engine whose
        circuit it cannot read would be guessing. It never raises on the row.

        An OPEN circuit is never selected, and only a *selected* run can
        succeed and close it, so whatever half-opens the circuit is the only
        way back. Half-open is selectable at reduced weight --
        domain/rotation.py's 0.25 -- which is exactly a probe.

        Both scheduled times count, and the earliest one wins. `resets_at` is
        a rate-limit window's own deadline; `probe_next_at` is the backoff
        EngineHealthService writes for a rejection that has no deadline --
        `CreditsExhausted` above all, which deliberately carries no
        `resets_at` and never will, because a credits balance has no clock.
        Reading only `resets_at` left a credit-exhausted engine excluded for
        the rest of the project unless a human edited `engine_health` by hand.

        `AuthenticationFailed` is the one rejection that gets neither time,
        and that is the decision, not an oversight: no amount of waiting
        fixes a credential, so inventing a deadline for it would be the same
        error as giving `CreditsExhausted` a `resets_at`. It stays OPEN --
        visible as `circuit=open, capacity_state=AuthenticationFailed` in
        `vibey status` and the dashboard, never silently dropped -- until a
        human re-authenticates. EngineHealthService half-opens it on the
        first preflight whose auth succeeds, so the human's fix is the probe
        trigger and no hand-edited row is needed there either.
        """
        state = Circuit.CIRCUIT_STATE_PARSER.known(str(record.circuit))
        if state is not CircuitState.OPEN:
            return state
        scheduled = tuple(at for at in (record.resets_at, record.probe_next_at) if at is not None)
        if scheduled and now >= min(scheduled):
            return CircuitState.HALF_OPEN
        return state

    @staticmethod
    def _known_cursors(cursors: tuple[RotationCursor, ...]) -> dict[EngineId, RotationCursor]:
        return {c.engine_id: c for c in cursors if isinstance(c.engine_id, EngineId)}

    async def select_engine(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = None,
        cost_aware: bool = False,
        affinity_engine: EngineId | None = None,
    ) -> tuple[EngineId, Selection]:
        """Select next engine using SWRR.

        Returns (engine_id, Selection with updated cursor state).
        Raises NoEligibleEngine if no engines meet requirements.
        """
        return await self.select_from(
            await self.weighted_candidates(
                project_id,
                requirement,
                allow_list=allow_list,
                cost_aware=cost_aware,
                affinity_engine=affinity_engine,
            )
        )

    async def select_from(self, weighted: WeightedCandidates) -> tuple[EngineId, Selection]:
        """SWRR over `weighted`'s candidates, sovereign tier first, then the cursor update:
        `select_engine`'s second half (ADR-0005). No candidate raises `NoEligibleEngine`."""
        self._require_candidates(weighted)
        # Sovereign before paid (sub-doctrine 8.a, ADR-0038): SWRR runs within the
        # most-preferred tier that can win a round. This replaced a hard-coded
        # "qwenloop only when nothing paid is eligible" filter -- the standby rule
        # ADR-0015 recorded as an open tension with 8.a.
        selection = Rotation.select(Rotation.preferred_tier(weighted.candidates))
        await self._commit(weighted.project_id, selection)
        return selection.engine_id, selection

    async def select_dispatched(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        *,
        policy: EngineDispatchPolicy,
        load: DispatchLoad,
        allow_list: frozenset[EngineId] | None = None,
        affinity_engine: EngineId | None = None,
    ) -> DispatchedSelection:
        """Select under a hybrid dispatch policy (ADR-0079).

        The same candidates `select_engine` builds, offered to SWRR as the dispatcher
        plans: a free local slot first, paid overflow only on its grounds. Raises
        `SlotHeld` when the plan is to hold the job for a local slot -- before any cursor
        moves -- and `NoEligibleEngine` as `select_engine` does.
        """
        weighted = await self.weighted_candidates(
            project_id, requirement, allow_list=allow_list, affinity_engine=affinity_engine
        )
        self._require_candidates(weighted)
        plan = self._dispatcher.plan(weighted.candidates, policy, load)
        if isinstance(plan, SlotHold):
            raise SlotHeld(plan)
        selection = Rotation.select(plan.candidates)
        await self._commit(project_id, selection)
        return DispatchedSelection(
            engine_id=selection.engine_id, selection=selection, overflow=plan.overflow
        )

    async def _commit(self, project_id: UUID, selection: Selection) -> None:
        """Write back the SWRR state of every candidate the round was offered."""
        updated_cursors = tuple(
            RotationCursor(
                project_id=project_id,
                engine_id=c.engine_id,
                current=c.current,
                order=c.order,
            )
            for c in selection.candidates
        )
        await self._cursor_repository.update_many(project_id, updated_cursors)

    @staticmethod
    def _require_candidates(weighted: WeightedCandidates) -> None:
        if weighted.candidates:
            return
        why = weighted.rejections
        raise NoEligibleEngine(
            f"No engines meet requirements for project {weighted.project_id}"
            + (f" ({'; '.join(why)})" if why else " (no engine has a health record)"),
            lasting=weighted.lasting,
        )

    @staticmethod
    def _exclusion(
        record: EngineHealthRecord,
        descriptor: EngineDescriptor,
        *,
        state: CircuitState | None,
        auth_valid: bool,
        requirement: JobRequirement,
    ) -> AdapterExclusion | None:
        """The first `Rotation.eligible` rule this row fails, in that order, or None.

        An open circuit is named with its capacity state and never a time, so a credits
        refusal cannot grow a deadline here (non-negotiable 2). A circuit state a newer
        vibey wrote reads as open: this selector cannot tell whether it admits a run.
        """
        engine = descriptor.engine_id.value
        if not record.installed:
            return AdapterExclusion(engine, ExclusionReason.NOT_INSTALLED)
        if not record.conformance_ok:
            return AdapterExclusion(engine, ExclusionReason.CONFORMANCE_FAILED)
        if not auth_valid:
            return AdapterExclusion(engine, ExclusionReason.AUTHENTICATION_STALE)
        if state is None or state is CircuitState.OPEN:
            return AdapterExclusion(
                engine,
                ExclusionReason.CIRCUIT_OPEN,
                capacity_state=record.capacity_state,
                detail=f"unrecognized circuit state {record.circuit}" if state is None else "",
            )
        if descriptor.engine_id in requirement.excluded:
            return AdapterExclusion(engine, ExclusionReason.EXCLUDED_BY_JOB)
        missing = requirement.capabilities - descriptor.capabilities
        if missing:
            names = ", ".join(sorted(capability.value for capability in missing))
            return AdapterExclusion(
                engine, ExclusionReason.MISSING_CAPABILITY, detail=f"missing {names}"
            )
        return None

    async def weighted_candidates(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = None,
        cost_aware: bool = False,
        affinity_engine: EngineId | None = None,
    ) -> WeightedCandidates:
        """Every eligible engine as an SWRR candidate, and why each other pool engine is not.

        `select_engine`'s first half (ADR-0046 §2). It never raises `NoEligibleEngine`: no
        candidate is an answer, and `select_from` turns it into one. The pool is
        `allow_list`, or every health row when it is None. A pool engine with no health row,
        or one `Rotation.eligible` refuses, gets one `AdapterExclusion` naming the first rule
        it fails. A row or pool member this worker has no descriptor for is skipped: this
        worker could never run it.
        """
        # Get health records
        health_records = await self._health_service.list_for_project(project_id)

        # Build EngineRuntime objects
        now = datetime.now(UTC)
        runtimes = []
        unreadable: list[EngineId] = []
        exclusions: list[AdapterExclusion] = []
        for record in health_records:
            # A health row a newer vibey wrote for an engine this one does not know
            # (vibey#287; #281's `claudeloop-local` is the first) is not a candidate:
            # this worker has no descriptor and no adapter for it.
            engine_id = record.engine_id
            if not isinstance(engine_id, EngineId):
                continue
            descriptor = self._descriptors.get(engine_id)
            if descriptor is None:
                continue
            state = self._circuit_state(record, now=now)

            # Check auth TTL
            auth_valid = (
                record.auth_ok_at is not None
                and (now - record.auth_ok_at) < EngineSelector.AUTH_TTL
            )

            if allow_list is None or engine_id in allow_list:
                exclusion = self._exclusion(
                    record,
                    descriptor,
                    state=state,
                    auth_valid=auth_valid,
                    requirement=requirement,
                )
                if exclusion is not None:
                    exclusions.append(exclusion)
            if state is None:
                unreadable.append(engine_id)
                continue

            circuit = Circuit(
                state=state,
                capacity=Available(),
                probe=None,
                consecutive_failures=record.consecutive_fail,
                ewma_failure=record.ewma_failure,
            )

            runtimes.append(
                EngineRuntime(
                    engine_id=engine_id,
                    descriptor=descriptor,
                    circuit=circuit,
                    installed=record.installed,
                    conformance_ok=record.conformance_ok,
                    auth_valid=auth_valid,
                    auth_detail=record.auth_detail,
                )
            )

        known = {runtime.engine_id for runtime in runtimes} | set(unreadable)
        rowless = sorted((allow_list or frozenset()) - known, key=lambda engine: engine.value)
        exclusions.extend(
            AdapterExclusion(engine.value, ExclusionReason.NO_HEALTH_ROW)
            for engine in rowless
            if engine in self._descriptors
        )
        ordered = tuple(sorted(exclusions, key=lambda exclusion: exclusion.engine_id))

        # Filter to eligible engines
        eligible_runtimes = Rotation.eligible(
            runtimes, requirement=requirement, allow_list=allow_list
        )
        if not eligible_runtimes:
            why = list(
                Rotation.rejections(runtimes, requirement=requirement, allow_list=allow_list)
            )
            why += [f"{engine.value}: its circuit state could not be read" for engine in unreadable]
            why += [f"{engine.value}: no health record for this project yet" for engine in rowless]
            # An unread circuit may clear; an engine with no row has not been judged.
            lasting = (
                not unreadable and not rowless and Rotation.lasting(runtimes, allow_list=allow_list)
            )
            return WeightedCandidates(project_id, (), ordered, tuple(why), lasting)

        # Get rotation cursors. A cursor a newer vibey keeps for an engine this one
        # does not know (vibey#287) is left out, so it neither counts toward "every
        # eligible engine has one" nor gets rewritten below.
        cursor_map = self._known_cursors(await self._cursor_repository.list_for_project(project_id))

        # Initialize cursors for any missing engines
        if len(cursor_map) < len(eligible_runtimes):
            all_engine_ids = tuple(self._descriptors.keys())
            await self._cursor_repository.initialize_for_project(project_id, all_engine_ids)
            cursor_map = self._known_cursors(
                await self._cursor_repository.list_for_project(project_id)
            )

        # Build candidates. Evidence is read once per selection, never per engine. A later
        # loop-level selector (ADR-0046) that reuses these candidates keeps this factor.
        factors = (
            {}
            if self._evidence is None
            else await self._evidence.factors(
                project_id, tuple(runtime.engine_id for runtime in eligible_runtimes)
            )
        )
        candidates: list[Candidate] = []
        for runtime in eligible_runtimes:
            cursor = cursor_map.get(runtime.engine_id)
            if cursor is None:
                # Shouldn't happen after initialization, but handle gracefully
                cursor = RotationCursor(
                    project_id=project_id,
                    engine_id=runtime.engine_id,
                    current=0,
                    order=len(candidates),
                )

            # Calculate factors
            h_factor = Rotation.health_factor(runtime.circuit)
            f_factor = Rotation.fidelity_factor(runtime.descriptor, requirement.effort)
            c_factor = 1.0  # Cost factor disabled by default
            a_factor = 2.0 if affinity_engine == runtime.engine_id else 1.0

            candidates.append(
                Candidate(
                    engine_id=runtime.engine_id,
                    base_weight=runtime.descriptor.base_weight,
                    current=cursor.current,
                    order=cursor.order,
                    health_factor=h_factor,
                    fidelity_factor=f_factor,
                    cost_factor=c_factor,
                    affinity_factor=a_factor,
                    tier=runtime.descriptor.tier,
                    evidence_factor=factors.get(runtime.engine_id, 1.0),
                )
            )
        return WeightedCandidates(project_id, tuple(candidates), ordered)
