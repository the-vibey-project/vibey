# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for loop_events.py event type mapping."""

import pytest

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.infrastructure.engine.services.loop_events import LoopEvents


def test_all_engines_have_mappings() -> None:
    """Every engine ID has an event mapping."""
    for engine_id in [
        EngineId.CLAUDELOOP,
        EngineId.CODEXLOOP,
    ]:
        assert engine_id in LoopEvents.LOOP_EVENT_MAP, f"{engine_id} missing from LOOP_EVENT_MAP"
        assert len(LoopEvents.LOOP_EVENT_MAP[engine_id]) > 0, f"{engine_id} map is empty"


def test_claudeloop_event_mapping_coverage() -> None:
    """Verify all real claudeloop event types from a captured run are mapped."""
    # Captured from a real, authenticated `vibey doctor --conformance
    # --engine claudeloop` run's events.jsonl.
    real_claudeloop_events = [
        "run.started",
        "preflight",
        "chatter.prompt",
        "turn.starting",
        "chatter.assistant",
        "turn.completed",
        "chatter.tool",
        "savepoint",
        "capacity.forecast",
        "finished",
    ]

    claudeloop_map = LoopEvents.LOOP_EVENT_MAP[EngineId.CLAUDELOOP]

    for event_type in real_claudeloop_events:
        assert event_type in claudeloop_map, f"Real claudeloop event '{event_type}' not mapped"


def test_claudeloop_finished_maps_to_verdict_rendered() -> None:
    """The 'finished' event must map to VerdictRendered for structured_verdict check."""
    result = LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "finished")
    assert result == EventKind.VERDICT_RENDERED, (
        f"'finished' must map to VerdictRendered, got {result}"
    )


def test_claudeloop_turn_events() -> None:
    """Only the runner's own turn boundaries are turns. Under the default
    log_chatter=summary, chatter.prompt and chatter.assistant fire every turn
    beside turn.starting and turn.completed -- mapping them to turn kinds
    counted every turn twice."""
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "turn.starting")
        == EventKind.TURN_REQUESTED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "turn.completed")
        == EventKind.TURN_COMPLETED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "chatter.prompt")
        == EventKind.TRANSCRIPT_RECORDED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "chatter.assistant")
        == EventKind.TRANSCRIPT_RECORDED
    )


def test_claudeloop_stream_deltas_stay_unmapped() -> None:
    """chatter.delta is a streamed fragment; chatter.assistant already
    carries the assembled text, so deltas are skipped rather than appended
    to the ledger one row per fragment."""
    assert LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "chatter.delta") is None


def test_claudeloop_session_events() -> None:
    """Verify session initialization events map to SESSION_SEEDED."""
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "run.started")
        == EventKind.SESSION_SEEDED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "preflight")
        == EventKind.SESSION_SEEDED
    )


def test_claudeloop_savepoint_event() -> None:
    """Verify the savepoint event maps correctly."""
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "savepoint")
        == EventKind.SAVEPOINT_CREATED
    )


def test_claudeloop_capacity_event() -> None:
    """capacity.forecast is proactive headroom telemetry emitted only while
    capacity IS available (see runner.py::_project_capacity) -- it must not
    map to CAPACITY_REJECTED, or
    every normal successful run would look capacity-constrained."""
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "capacity.forecast")
        == EventKind.BUDGET_SPENT
    )


def test_claudeloop_tool_invocation() -> None:
    """Verify chatter.tool maps to TOOL_INVOKED."""
    assert (
        LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "chatter.tool")
        == EventKind.TOOL_INVOKED
    )


def test_claudeloop_unknown_event_returns_none() -> None:
    """Unknown event types (including the old fabricated mapping's own
    entries, now removed) return None and are gracefully skipped."""
    assert LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "unknown.event.type") is None
    assert LoopEvents.translate_event_type(EngineId.CLAUDELOOP, "session.started") is None


def test_codexloop_event_mapping_coverage() -> None:
    """Verify the real `codex exec --json` vocabulary is mapped.

    Sourced from codexloop's own infrastructure/agent/events.py::JsonlParser
    -- the exact type strings it recognizes -- not a live capture, since
    codexloop's own event sink isn't wired to events.jsonl yet (see
    docs/plans/fleet/c4-wire-events-sink-codexloop.md).
    """
    real_codexloop_events = [
        "thread.started",
        "turn.started",
        "turn.completed",
        "turn.failed",
        "item.started",
        "item.completed",
        "rate_limits.updated",
    ]

    codexloop_map = LoopEvents.LOOP_EVENT_MAP[EngineId.CODEXLOOP]

    for event_type in real_codexloop_events:
        assert event_type in codexloop_map, f"Real codexloop event '{event_type}' not mapped"


def test_codexloop_session_and_turn_events() -> None:
    """Verify session/turn events map correctly."""
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "thread.started")
        == EventKind.SESSION_SEEDED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "turn.started")
        == EventKind.TURN_REQUESTED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "turn.completed")
        == EventKind.TURN_COMPLETED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "turn.failed")
        == EventKind.TURN_COMPLETED
    )


def test_codexloop_item_events_map_to_tool_invoked() -> None:
    """Verify item.started/item.completed map to TOOL_INVOKED."""
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "item.started")
        == EventKind.TOOL_INVOKED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "item.completed")
        == EventKind.TOOL_INVOKED
    )


def test_codexloop_rate_limits_event() -> None:
    """rate_limits.updated is proactive plan/window telemetry folded into
    TurnSignals for classification (domain/classify.py) -- it is never
    itself a rejection, so it must not map to CAPACITY_REJECTED."""
    assert (
        LoopEvents.translate_event_type(EngineId.CODEXLOOP, "rate_limits.updated")
        == EventKind.BUDGET_SPENT
    )


def test_codexloop_ambiguous_events_are_unmapped() -> None:
    """ "error" and "event_msg" carry payload-dependent meaning this
    string-keyed map can't resolve -- they must be skipped, not guessed."""
    assert LoopEvents.translate_event_type(EngineId.CODEXLOOP, "error") is None
    assert LoopEvents.translate_event_type(EngineId.CODEXLOOP, "event_msg") is None


def test_codexloop_unknown_event_returns_none() -> None:
    """Unknown event types (including the old fabricated mapping's own
    entries, now removed) return None and are gracefully skipped."""
    assert LoopEvents.translate_event_type(EngineId.CODEXLOOP, "unknown.event.type") is None
    assert LoopEvents.translate_event_type(EngineId.CODEXLOOP, "thread.message.user") is None
    assert LoopEvents.translate_event_type(EngineId.CODEXLOOP, "output.verdict") is None


def test_gptossloop_reads_through_qwenloops_one_map() -> None:
    """ADR-0064: one runner, one map -- an alias, not a copy that could drift from it."""
    assert (
        LoopEvents.LOOP_EVENT_MAP[EngineId.GPTOSSLOOP]
        is LoopEvents.LOOP_EVENT_MAP[EngineId.QWENLOOP]
    )


def test_qwenloop_turn_and_delta_events() -> None:
    """text_delta is one streamed fragment of an answer -- many per turn --
    so it is transcript; qwenloop's own turn.completed is the turn."""
    assert (
        LoopEvents.translate_event_type(EngineId.QWENLOOP, "turn.completed")
        == EventKind.TURN_COMPLETED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.QWENLOOP, "text_delta")
        == EventKind.TRANSCRIPT_RECORDED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.QWENLOOP, "tool_result") == EventKind.TOOL_INVOKED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.QWENLOOP, "completed")
        == EventKind.VERDICT_RENDERED
    )
    assert (
        LoopEvents.translate_event_type(EngineId.QWENLOOP, "failed") == EventKind.VERDICT_RENDERED
    )


# The whole table, engine by engine. Exact equality on purpose: a new entry
# or a changed kind is a decision about what the ledger -- and the budget
# brake that counts TURN_COMPLETED from it -- sees, and it should have to
# change this table in the same diff.
_EXPECTED_MAPS: dict[EngineId, dict[str, EventKind]] = {
    EngineId.CLAUDELOOP: {
        "run.started": EventKind.SESSION_SEEDED,
        "preflight": EventKind.SESSION_SEEDED,
        "turn.starting": EventKind.TURN_REQUESTED,
        "chatter.prompt": EventKind.TRANSCRIPT_RECORDED,
        "chatter.assistant": EventKind.TRANSCRIPT_RECORDED,
        "turn.completed": EventKind.TURN_COMPLETED,
        "chatter.tool": EventKind.TOOL_INVOKED,
        "savepoint": EventKind.SAVEPOINT_CREATED,
        "capacity.forecast": EventKind.BUDGET_SPENT,
        "finished": EventKind.VERDICT_RENDERED,
    },
    # claudeloop-local uses the same binary event vocabulary through a local
    # backend profile; the implementation table aliases this map as well.
    EngineId.CLAUDELOOP_LOCAL: {
        "run.started": EventKind.SESSION_SEEDED,
        "preflight": EventKind.SESSION_SEEDED,
        "turn.starting": EventKind.TURN_REQUESTED,
        "chatter.prompt": EventKind.TRANSCRIPT_RECORDED,
        "chatter.assistant": EventKind.TRANSCRIPT_RECORDED,
        "turn.completed": EventKind.TURN_COMPLETED,
        "chatter.tool": EventKind.TOOL_INVOKED,
        "savepoint": EventKind.SAVEPOINT_CREATED,
        "capacity.forecast": EventKind.BUDGET_SPENT,
        "finished": EventKind.VERDICT_RENDERED,
    },
    EngineId.CODEXLOOP: {
        "thread.started": EventKind.SESSION_SEEDED,
        "turn.started": EventKind.TURN_REQUESTED,
        "turn.completed": EventKind.TURN_COMPLETED,
        "turn.failed": EventKind.TURN_COMPLETED,
        "item.started": EventKind.TOOL_INVOKED,
        "item.completed": EventKind.TOOL_INVOKED,
        "rate_limits.updated": EventKind.BUDGET_SPENT,
        "run.verdict": EventKind.VERDICT_RENDERED,
    },
    EngineId.QWENLOOP: {
        "run.started": EventKind.SESSION_SEEDED,
        "text_delta": EventKind.TRANSCRIPT_RECORDED,
        "turn.completed": EventKind.TURN_COMPLETED,
        "tool_result": EventKind.TOOL_INVOKED,
        "completed": EventKind.VERDICT_RENDERED,
        "failed": EventKind.VERDICT_RENDERED,
    },
}
# gptossloop is the qwenloop runner on GPT-OSS: the same events, read the same way.
_EXPECTED_MAPS[EngineId.GPTOSSLOOP] = _EXPECTED_MAPS[EngineId.QWENLOOP]


def test_every_engine_has_a_mapping_table() -> None:
    assert set(LoopEvents.LOOP_EVENT_MAP) == set(EngineId)
    assert set(_EXPECTED_MAPS) == set(EngineId)


@pytest.mark.parametrize("engine_id", list(EngineId), ids=lambda e: e.value)
def test_mapping_table_is_exactly_the_expected_one(engine_id: EngineId) -> None:
    assert LoopEvents.LOOP_EVENT_MAP[engine_id] == _EXPECTED_MAPS[engine_id]


# The one event type per engine that closes a real turn. codexloop has two
# because codex ends every turn with exactly one of them -- turn.completed or
# turn.failed, never both -- so a turn still yields exactly one TURN_COMPLETED.
_TURN_BOUNDARIES: dict[EngineId, frozenset[str]] = {
    EngineId.CLAUDELOOP: frozenset({"turn.completed"}),
    EngineId.CLAUDELOOP_LOCAL: frozenset({"turn.completed"}),
    EngineId.CODEXLOOP: frozenset({"turn.completed", "turn.failed"}),
    EngineId.GPTOSSLOOP: frozenset({"turn.completed"}),
    EngineId.QWENLOOP: frozenset({"turn.completed"}),
}


@pytest.mark.parametrize("engine_id", list(EngineId), ids=lambda e: e.value)
def test_only_a_turn_boundary_maps_to_turn_completed(engine_id: EngineId) -> None:
    """LedgerBudgetSource counts every TURN_COMPLETED as a turn against
    max_cycle_turns, so nothing but the runner's own turn boundary may map
    to it -- not chatter, not stream deltas."""
    turn_types = {
        event_type
        for event_type, kind in LoopEvents.LOOP_EVENT_MAP[engine_id].items()
        if kind is EventKind.TURN_COMPLETED
    }
    assert turn_types == _TURN_BOUNDARIES[engine_id]


@pytest.mark.parametrize("engine_id", list(EngineId), ids=lambda e: e.value)
def test_at_most_one_event_type_requests_a_turn(engine_id: EngineId) -> None:
    requested = [
        event_type
        for event_type, kind in LoopEvents.LOOP_EVENT_MAP[engine_id].items()
        if kind is EventKind.TURN_REQUESTED
    ]
    assert len(requested) <= 1


def test_no_loop_event_type_maps_to_capabilities_snapshotted() -> None:
    """`LoopCapabilitiesSnapshotted` is vibey's record of what a run was given, written before
    the engine starts (SP-LOOPS Phase 4). No runner event may translate onto it, so an engine
    can never claim, or overwrite, the snapshot it was handed."""
    for engine_id, table in LoopEvents.LOOP_EVENT_MAP.items():
        assert EventKind.LOOP_CAPABILITIES_SNAPSHOTTED not in table.values(), engine_id
        for event_type in table:
            assert (
                LoopEvents.translate_event_type(engine_id, event_type)
                is not EventKind.LOOP_CAPABILITIES_SNAPSHOTTED
            )
        assert LoopEvents.translate_event_type(engine_id, "LoopCapabilitiesSnapshotted") is None
