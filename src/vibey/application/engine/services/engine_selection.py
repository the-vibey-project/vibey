# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.selection_inputs import SelectionInputs
from vibey.application.engine.services.interfaces.engine_selection_interface import (
    EngineSelectionInterface,
)
from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.escalation_exhausted import EscalationExhausted
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.effort_support import EffortSupport
from vibey.domain.engine.services.engine import Engine


class EngineSelection(EngineSelectionInterface):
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

    @staticmethod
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
                if (engine := Engine.engine_id_parser().known(str(entry))) is not None
            )

        if job.kind == "build.verify":
            # The diff review runs at LOW and must come from a different engine
            # than the implementer (phase-protocols.md 2.3).
            implementer = Engine.engine_id_parser().known(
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
            base = EffortSupport.PHASE_BASE_EFFORT[Phase.BUILD]
            attempt = max(job.attempts, 1)
            try:
                effort = EffortSupport.effort_for_attempt(base, attempt)
            except EscalationExhausted:
                # Selection must never raise here: the handler owns the
                # exhausted-ladder Park. Select as if HIGH so a needless
                # nack/crash can't preempt the human gate.
                effort = Effort.HIGH
            previous = Engine.engine_id_parser().known(job.assigned_engine or "")
            if attempt > 1 and previous is not None:
                previous_effort = EffortSupport.effort_for_attempt(
                    base, min(attempt - 1, EffortSupport.BUILD_LADDER_EXHAUSTED)
                )
                if EffortSupport.forces_rotation(previous_effort, effort) and (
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

    @staticmethod
    def _capacity_state_from_defer(defer: Defer) -> EngineCapacity.CapacityState:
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
