# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two loops: a forward-compatible reader, the preference, membership, default adapters
(ADR-0046 sections 1 and 2, issue #544)."""

import dataclasses

import pytest

from vibey.domain.engine.effort import Effort
from vibey.domain.engine.engine import (
    LOOP_BY_TIER,
    TIER_PREFERENCE,
    Capability,
    EngineDescriptor,
    EngineId,
    EngineInvocation,
    EngineTier,
    IsolationLevel,
    Loop,
)
from vibey.domain.engine.interfaces import StringValueInterface, UnrecognizedValueInterface
from vibey.domain.engine.interfaces.loop_interface import LoopMembershipInterface
from vibey.domain.engine.loop import (
    DEFAULT_ADAPTER,
    LOOP_ID_PARSER,
    LOOP_MEMBERSHIP,
    LOOP_PREFERENCE,
    LoopId,
    LoopMembership,
    UnrecognizedLoopId,
)
from vibey.domain.engine.rotation import Candidate


def _descriptor() -> EngineDescriptor:
    return EngineDescriptor(
        engine_id=EngineId.CODEXLOOP,
        binary="codexloop",
        min_version="1.0.0",
        state_dir=".codexloop",
        done_marker="CODEXLOOP_TASK_FULLY_COMPLETE",
        auth_env=("OPENAI_API_KEY",),
        capabilities=frozenset({Capability.STRUCTURED_VERDICT}),
        effort_projection={effort: EngineInvocation((), achieved=effort) for effort in Effort},
        session_verb="resume",
        isolation_flags={IsolationLevel.WORKTREE: ()},
        cost_per_mtok_in=1.0,
        cost_per_mtok_out=2.0,
        context_window=128_000,
    )


def _tiered(engine_id: EngineId, tier: EngineTier, *, order: int) -> Candidate:
    return Candidate(
        engine_id=engine_id,
        base_weight=1,
        current=0,
        order=order,
        health_factor=1.0,
        fidelity_factor=1.0,
        cost_factor=1.0,
        affinity_factor=1.0,
        tier=tier,
    )


def test_there_are_exactly_two_loops() -> None:
    assert [loop.value for loop in LoopId] == ["sovereignloop", "paidloop"]


def test_loop_id_is_the_one_loop_enum() -> None:
    assert LoopId is Loop


def test_a_stored_loop_id_reads_forward_compatibly() -> None:
    assert LOOP_ID_PARSER.parse("thirdloop") == UnrecognizedLoopId("thirdloop")
    assert LOOP_ID_PARSER.known("thirdloop") is None
    assert LOOP_ID_PARSER.parse("paidloop") is Loop.PAIDLOOP
    assert str(UnrecognizedLoopId("thirdloop")) == "thirdloop"
    with pytest.raises(ValueError, match="paidloop"):
        UnrecognizedLoopId("paidloop")


def test_loop_preference_is_sovereign_first() -> None:
    assert LOOP_PREFERENCE == (Loop.SOVEREIGNLOOP, Loop.PAIDLOOP)


def test_every_tier_belongs_to_exactly_one_loop() -> None:
    assert set(LOOP_BY_TIER) == set(EngineTier)
    assert set(LOOP_BY_TIER.values()) == set(Loop)


def test_loop_preference_follows_the_tier_preference() -> None:
    assert tuple(LOOP_BY_TIER[tier] for tier in TIER_PREFERENCE) == LOOP_PREFERENCE


def test_each_loop_has_its_default_adapter() -> None:
    assert DEFAULT_ADAPTER[Loop.PAIDLOOP] is EngineId.CLAUDELOOP
    assert DEFAULT_ADAPTER[Loop.SOVEREIGNLOOP] is EngineId.GPTOSSLOOP
    for loop in Loop:
        assert LOOP_MEMBERSHIP.default_adapter(loop) is DEFAULT_ADAPTER[loop]


def test_membership_follows_the_descriptor_tier() -> None:
    local = dataclasses.replace(_descriptor(), tier=EngineTier.LOCAL)
    assert LOOP_MEMBERSHIP.loop_of(local) is Loop.SOVEREIGNLOOP
    assert LOOP_MEMBERSHIP.loop_of(_descriptor()) is Loop.PAIDLOOP


def test_split_keeps_both_loops_and_the_input_order() -> None:
    paid_a = _tiered(EngineId.CLAUDELOOP, EngineTier.PAID, order=0)
    local_a = _tiered(EngineId.GPTOSSLOOP, EngineTier.LOCAL, order=1)
    paid_b = _tiered(EngineId.CODEXLOOP, EngineTier.PAID, order=2)
    split = LOOP_MEMBERSHIP.split([paid_a, local_a, paid_b])
    assert dict(split) == {Loop.SOVEREIGNLOOP: (local_a,), Loop.PAIDLOOP: (paid_a, paid_b)}
    empty = LOOP_MEMBERSHIP.split([])
    assert dict(empty) == {Loop.SOVEREIGNLOOP: (), Loop.PAIDLOOP: ()}
    assert list(empty) == list(Loop)


def test_the_tables_are_read_only() -> None:
    with pytest.raises(TypeError):
        LOOP_BY_TIER[EngineTier.LOCAL] = Loop.PAIDLOOP  # type: ignore[index]
    with pytest.raises(TypeError):
        DEFAULT_ADAPTER[Loop.PAIDLOOP] = EngineId.CODEXLOOP  # type: ignore[index]


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(LoopMembership(), LoopMembershipInterface)
    assert isinstance(LOOP_MEMBERSHIP, LoopMembershipInterface)
    assert isinstance(Loop.PAIDLOOP, StringValueInterface)
    assert isinstance(UnrecognizedLoopId("x"), UnrecognizedValueInterface)
