# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A loop stores each route once, and its round-robin cursors (#558)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import structlog

from tests.fakes.loops import InMemoryLoopCursorStore, InMemoryRouteStore
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.seat_cursor import SeatCursor
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.infrastructure.engine.repositories.interfaces.loop_cursor_store_interface import (
    LoopCursorStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.route_store_interface import (
    RouteStoreInterface,
)
from vibey.infrastructure.engine.repositories.loop_cursor_store import LoopCursorStore
from vibey.infrastructure.engine.repositories.route_store import RouteStore

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)


def _routed(
    route_id: UUID | None = None, *, seat: str = "gpt-oss-20b", at: datetime = NOW
) -> RunRouted:
    return RunRouted(
        route_id=route_id or uuid4(),
        loop_id=Loop.SOVEREIGNLOOP,
        status=RouteStatus.ROUTED,
        engine_id="sovereignloop",
        seat=seat,
        model="gpt-oss:20b",
        switched=False,
        reason="resident",
        routed_at=at,
        route_ms=1.5,
        seat_depth=0,
        seat_oldest_wait_seconds=None,
    )


def test_create_once_stores_and_returns_the_route(tmp_path: Path) -> None:
    store, routed = RouteStore(tmp_path), _routed()

    assert store.create_once(routed) == routed
    assert store.get(routed.route_id) == routed
    assert (tmp_path / "routes" / f"{routed.route_id}.json").exists()


def test_a_second_create_returns_the_stored_route_unchanged(tmp_path: Path) -> None:
    store, route_id = RouteStore(tmp_path), uuid4()
    first = store.create_once(_routed(route_id))

    assert store.create_once(_routed(route_id, seat="qwen3-coder-30b")) == first
    assert store.get(route_id) == first


def test_get_is_none_for_a_missing_or_unreadable_record(tmp_path: Path) -> None:
    store, route_id = RouteStore(tmp_path), uuid4()
    with structlog.testing.capture_logs() as logs:
        assert store.get(route_id) is None
    assert logs == []

    (tmp_path / "routes").mkdir()
    path = tmp_path / "routes" / f"{route_id}.json"
    for body in (b"not json", RunProtocolCodec().to_bytes(_routed())):
        path.write_bytes(body)
        with structlog.testing.capture_logs() as logs:
            assert store.get(route_id) is None
        assert [e["event"] for e in logs] == ["route_record_unreadable"]


def test_create_once_replaces_an_unreadable_record(tmp_path: Path) -> None:
    store, routed = RouteStore(tmp_path), _routed()
    (tmp_path / "routes").mkdir()
    (tmp_path / "routes" / f"{routed.route_id}.json").write_bytes(b"garbage")

    with structlog.testing.capture_logs() as logs:
        assert store.create_once(routed) == routed

    assert store.get(routed.route_id) == routed
    assert "route_record_replaced" in [e["event"] for e in logs]
    assert list(tmp_path.rglob("*.tmp")) == []


def test_prune_removes_only_older_routes(tmp_path: Path) -> None:
    store = RouteStore(tmp_path)
    assert store.prune(NOW) == 0
    old = store.create_once(_routed(at=NOW - timedelta(hours=2)))
    recent = store.create_once(_routed(at=NOW - timedelta(minutes=5)))
    garbage = tmp_path / "routes" / "garbage.json"
    garbage.write_bytes(b"x")
    unreadable = tmp_path / "routes" / f"{uuid4()}.json"
    unreadable.write_bytes(b"x")

    assert store.prune(NOW - timedelta(hours=1)) == 1

    assert store.get(old.route_id) is None
    assert store.get(recent.route_id) == recent
    assert garbage.exists() and unreadable.exists()


def test_cursors_round_trip_per_project_and_for_none(tmp_path: Path) -> None:
    store, project = LoopCursorStore(tmp_path), uuid4()
    cursors = (SeatCursor("claudeloop", -1, 0), SeatCursor("codexloop", 1, 1))

    store.save(project, cursors)
    store.save(None, cursors[:1])

    assert store.load(project) == cursors
    assert store.load(None) == cursors[:1]
    assert (tmp_path / "cursors" / "_.json").exists()
    assert store.load(uuid4()) == ()


def test_saving_cursors_replaces_the_file_whole(tmp_path: Path) -> None:
    store = LoopCursorStore(tmp_path)
    store.save(None, (SeatCursor("a", 1, 0),))
    store.save(None, (SeatCursor("b", 2, 0),))

    assert store.load(None) == (SeatCursor("b", 2, 0),)
    assert len(list((tmp_path / "cursors").iterdir())) == 1


def test_unreadable_cursors_load_empty(tmp_path: Path) -> None:
    store = LoopCursorStore(tmp_path)
    (tmp_path / "cursors").mkdir()
    path = tmp_path / "cursors" / "_.json"
    bodies = (
        "not json",
        '{"a": 1}',
        "[1]",
        '[{"engine_id": "x"}]',
        '[{"engine_id": "x", "current": "no", "order": 0}]',
    )
    for body in bodies:
        path.write_text(body, encoding="utf-8")
        with structlog.testing.capture_logs() as logs:
            assert store.load(None) == ()
        assert [e["event"] for e in logs] == ["loop_cursors_unreadable"]


def test_the_stores_and_their_fakes_satisfy_their_interfaces(tmp_path: Path) -> None:
    assert isinstance(RouteStore(tmp_path), RouteStoreInterface)
    assert isinstance(InMemoryRouteStore(), RouteStoreInterface)
    assert isinstance(LoopCursorStore(tmp_path), LoopCursorStoreInterface)
    assert isinstance(InMemoryLoopCursorStore(), LoopCursorStoreInterface)
    routes, route_id = InMemoryRouteStore(), uuid4()
    first = routes.create_once(_routed(route_id, at=NOW - timedelta(hours=2)))
    assert routes.create_once(_routed(route_id, seat="other")) == first
    assert routes.get(route_id) == first and routes.created == [route_id]
    assert routes.prune(NOW) == 1
    cursors = InMemoryLoopCursorStore()
    cursors.save(None, [SeatCursor("a", 1, 0)])
    assert cursors.load(None) == (SeatCursor("a", 1, 0),)
    assert cursors.saves == [(None, (SeatCursor("a", 1, 0),))]
