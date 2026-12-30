# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_runtime import EngineRuntime
from vibey.domain.engine.models.job_requirement import JobRequirement
from vibey.domain.engine.models.no_eligible_engine import NoEligibleEngine
from vibey.domain.engine.models.selection import Selection
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.rotation_interface import RotationInterface


class Rotation(RotationInterface):
    """Engine rotation: eligibility filtering and nginx's Smooth Weighted Round
    Robin over the eligible set (ADR-0005)."""

    @staticmethod
    def eligible(
        runtimes: Sequence[EngineRuntime],
        *,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = None,
    ) -> tuple[EngineRuntime, ...]:
        result = []
        for runtime in runtimes:
            if not runtime.installed or not runtime.conformance_ok or not runtime.auth_valid:
                continue
            if runtime.circuit.state is CircuitState.OPEN:
                continue
            if runtime.engine_id in requirement.excluded:
                continue
            if allow_list is not None and runtime.engine_id not in allow_list:
                continue
            if not requirement.capabilities <= runtime.descriptor.capabilities:
                continue
            result.append(runtime)
        return tuple(result)

    @staticmethod
    def rejections(
        runtimes: Sequence[EngineRuntime],
        *,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = None,
    ) -> tuple[str, ...]:
        """Why each engine `eligible` turned down, one phrase per engine, in the order given.

        `eligible` answers "which"; this answers "why not", for the message a job is deferred
        with. Before it, a worker that could not place a job said only "No engines meet
        requirements" and nothing about which requirement: an engine not conformant, a login that
        had gone stale, an open circuit and the engine a retry must rotate away from all read the
        same, and each needs a different fix. The rules are exactly `eligible`'s, in its order.
        """
        out = []
        for runtime in runtimes:
            reasons = []
            if not runtime.installed:
                reasons.append("not installed")
            if not runtime.conformance_ok:
                reasons.append("not conformant (run `vibey doctor --conformance`)")
            if not runtime.auth_valid:
                reasons.append(
                    f"its login check failed ({runtime.auth_detail})"
                    if runtime.auth_detail
                    else "its login check is stale or failed"
                )
            if runtime.circuit.state is CircuitState.OPEN:
                reasons.append("its circuit is open")
            if runtime.engine_id in requirement.excluded:
                reasons.append("excluded for this attempt (a retry that must rotate away)")
            if allow_list is not None and runtime.engine_id not in allow_list:
                reasons.append("not in this worker's --engines")
            if not requirement.capabilities <= runtime.descriptor.capabilities:
                reasons.append("lacks a capability the job needs")
            if reasons:
                out.append(f"{runtime.engine_id.value}: {', '.join(reasons)}")
        return tuple(out)

    @staticmethod
    def lasting(
        runtimes: Sequence[EngineRuntime], *, allow_list: frozenset[EngineId] | None = None
    ) -> bool:
        """Whether every engine in the pool is out for a cause waiting cannot fix: not
        installed, not conformant, or a failed login. An open circuit, a full capacity or
        a forced rotation clears by itself. An empty pool says nothing."""
        pooled = [r for r in runtimes if allow_list is None or r.engine_id in allow_list]
        return bool(pooled) and not any(
            r.installed and r.conformance_ok and r.auth_valid for r in pooled
        )

    @staticmethod
    def preferred_tier(candidates: Sequence[Candidate]) -> tuple[Candidate, ...]:
        """The candidates of the most-preferred tier that can win a round (ADR-0143).

        Tiers are tried in `TIER_PREFERENCE` order, and SWRR runs *within* the first one
        holding a candidate with a positive effective weight. Which local engines are
        candidates at all is decided before this: only those the operator named. Weight is
        the test, not mere presence, so a tier whose every member has decayed to zero
        cannot strand a job that a healthy engine of the other tier could take.

        When no tier qualifies, every candidate is returned unchanged and `select`
        raises its own NoEligibleEngine, which is the truthful answer.
        """
        for tier in Engine.TIER_PREFERENCE:
            in_tier = tuple(c for c in candidates if c.tier is tier)
            if any(c.effective_weight > 0 for c in in_tier):
                return in_tier
        return tuple(candidates)

    @staticmethod
    def health_factor(circuit: Circuit) -> float:
        """1.0 closed, 0.25 half-open, 0.0 open; closed decays on recent failures.

        Half-open is deliberately a quarter, not a half (ADR-0005): the circuit is
        being *tested*, so it should win a round only when the alternatives are
        genuinely worse -- not on even footing with a healthy engine.
        """
        if circuit.state is CircuitState.OPEN:
            return 0.0
        if circuit.state is CircuitState.HALF_OPEN:
            return 0.25
        return max(0.0, 1.0 - circuit.ewma_failure)

    @staticmethod
    def fidelity_factor(descriptor: EngineDescriptor, requested: Effort) -> float:
        """1.0 at the requested tier, 0.7 one tier below, 0.5 two or more below.

        An engine that saturates far below what was asked for is a worse answer
        than one that just misses, so the penalty has to have more than one step.
        """
        achieved = descriptor.invoke(requested).achieved
        shortfall = int(requested) - int(achieved)
        if shortfall <= 0:
            return 1.0
        return 0.7 if shortfall == 1 else 0.5

    @staticmethod
    def cost_factor(descriptor: EngineDescriptor, *, median_cost: float, enabled: bool) -> float:
        if not enabled or median_cost <= 0:
            return 1.0
        engine_cost = descriptor.cost_per_mtok_in + descriptor.cost_per_mtok_out
        ratio = median_cost / engine_cost if engine_cost > 0 else 1.0
        return min(1.5, max(0.5, ratio))

    @staticmethod
    def affinity_factor(*, holds_warm_session: bool, rotation_forced: bool) -> float:
        """2.0 for a warm session, unless rotation is forced (ADR-0005).

        This is what makes an ordinary retry stay put. Rotating on every retry
        means a handoff on every retry: maximum cost, maximum chance the no-loss
        gate has to work, zero benefit. It has to outweigh normal health and cost
        variation to actually hold the session, which a 1.2 nudge does not.
        """
        if rotation_forced:
            return 1.0
        return 2.0 if holds_warm_session else 1.0

    @staticmethod
    def select(candidates: Sequence[Candidate]) -> Selection:
        """Smooth Weighted Round Robin (nginx's algorithm).

        Requires each candidate's engine_id to be unique in the input -- there
        are only four known engines, and the rotator never offers the same one
        twice in a single selection round.
        """
        if not candidates:
            raise NoEligibleEngine("no candidates to select from")

        engine_ids = [c.engine_id for c in candidates]
        if len(set(engine_ids)) != len(engine_ids):
            raise ValueError("select() requires unique engine_id per candidate")

        if all(c.effective_weight == 0 for c in candidates):
            raise NoEligibleEngine("every candidate has effective_weight 0")

        total_weight = sum(c.effective_weight for c in candidates)
        bumped = {c.engine_id: c.current + c.effective_weight for c in candidates}

        winner = max(candidates, key=lambda c: (bumped[c.engine_id], -c.order))
        bumped[winner.engine_id] -= total_weight

        updated = tuple(replace(c, current=bumped[c.engine_id]) for c in candidates)
        return Selection(engine_id=winner.engine_id, candidates=updated)
