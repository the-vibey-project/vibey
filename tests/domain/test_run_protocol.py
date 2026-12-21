# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two-loop run protocol's messages and queue names (ADR-0046 §3)."""

import dataclasses
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from vibey.domain.engine.services.interfaces.string_value_interface import StringValueInterface

from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_candidate import (
    RouteCandidate,
)
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.interfaces.run_queue_names_interface import RunQueueNamesInterface
from vibey.domain.engine.services.run_protocol import RunProtocol
from vibey.domain.engine.services.run_queue_names import RunQueueNames

NOW = datetime(2026, 9, 22, 10, 0, tzinfo=UTC)
NAIVE = datetime(2026, 9, 22)
ID = UUID(int=1)


def _route() -> RouteRequest:
    return RouteRequest(
        route_id=ID,
        loop_id=Loop.PAIDLOOP,
        project_id=None,
        candidates=(RouteCandidate("claudeloop", 1), RouteCandidate("codexloop", 1)),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=NOW,
        caller="router",
    )


def _routed() -> RunRouted:
    return RunRouted(
        route_id=ID,
        loop_id=Loop.PAIDLOOP,
        status=RouteStatus.ROUTED,
        engine_id="claudeloop",
        seat="claudeloop",
        model=None,
        switched=False,
        reason="",
        routed_at=NOW,
        route_ms=1.5,
        seat_depth=0,
        seat_oldest_wait_seconds=None,
    )


def _request() -> RunRequest:
    return RunRequest(
        run_id=ID,
        loop_id=Loop.PAIDLOOP,
        engine_id="claudeloop",
        route_id=ID,
        model_pin=None,
        purpose=RunPurpose.RUN,
        args=("--print",),
        cwd="/work/repo",
        run_dir=None,
        supersedes=None,
        deadline_seconds=600,
        start_by=NOW,
        capture_output=True,
        requested_at=NOW,
        caller="router",
    )


def _accepted() -> RunAccepted:
    return RunAccepted(
        run_id=ID,
        loop_id=Loop.PAIDLOOP,
        engine_id="claudeloop",
        seat="claudeloop",
        model=None,
        instance="host-1",
        pid=42,
        started_at=NOW,
        queued_seconds=0.5,
    )


def _progress() -> RunProgress:
    return RunProgress(run_id=ID, seq=1, line="working")


def _result() -> RunResult:
    return RunResult(
        run_id=ID,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="",
        stdout=None,
        stderr=None,
        cached_at=NOW,
    )


def _control() -> RunControl:
    return RunControl(run_id=ID, command=RunControlCommand.STOP, text=None, supersedes=None)


FACTORIES: list[Callable[[], Any]] = [
    _route,
    _routed,
    _request,
    _accepted,
    _progress,
    _result,
    _control,
]


def test_schema_constants() -> None:
    assert (
        RunProtocol.SCHEMA_ROUTE,
        RunProtocol.SCHEMA_ROUTED,
        RunProtocol.SCHEMA_REQUEST,
        RunProtocol.SCHEMA_ACCEPTED,
        RunProtocol.SCHEMA_PROGRESS,
        RunProtocol.SCHEMA_RESULT,
        RunProtocol.SCHEMA_CONTROL,
    ) == (
        "vibey.run.route/1",
        "vibey.run.routed/1",
        "vibey.run.request/1",
        "vibey.run.accepted/1",
        "vibey.run.progress/1",
        "vibey.run.result/1",
        "vibey.run.control/1",
    )


def test_enum_values() -> None:
    assert [s.value for s in RunStatus] == [
        "exited",
        "superseded",
        "abandoned",
        "rejected",
        "dead_lettered",
        "deadline_exceeded",
        "unroutable",
    ]
    assert [s.value for s in RouteStatus] == ["routed", "unroutable", "dead_lettered"]
    assert [s.value for s in RunControlCommand] == [
        "stop",
        "wind_down",
        "prompt-now",
        "prompt-at-break",
        "supersede",
    ]
    assert [s.value for s in RunPurpose] == ["run", "probe"]


@pytest.mark.parametrize("factory", FACTORIES)
def test_valid_messages_construct(factory: Callable[[], Any]) -> None:
    assert factory() is not None


@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (_route, "requested_at"),
        (_routed, "routed_at"),
        (_request, "start_by"),
        (_request, "requested_at"),
        (_accepted, "started_at"),
        (_result, "finished_at"),
        (_result, "started_at"),
        (_result, "cached_at"),
    ],
)
def test_naive_datetimes_are_refused(factory: Callable[[], Any], field: str) -> None:
    with pytest.raises(ValueError, match=f"{field} must be timezone-aware"):
        replace(factory(), **{field: NAIVE})


def test_optional_result_datetimes_may_be_absent() -> None:
    result = replace(_result(), started_at=None, cached_at=None)
    assert result.started_at is None and result.cached_at is None


@pytest.mark.parametrize(
    "build",
    [
        lambda: RunSupersede("k", -1),
        lambda: RouteCandidate("claudeloop", -1),
        lambda: replace(_route(), min_context=0),
        lambda: replace(_request(), deadline_seconds=0),
        lambda: replace(_accepted(), queued_seconds=-0.5),
        lambda: replace(_progress(), seq=0),
        lambda: replace(_routed(), route_ms=-1.0),
    ],
)
def test_lower_bounds_are_enforced(build: Callable[[], Any]) -> None:
    with pytest.raises(ValueError, match="must be at least"):
        build()


def test_a_minimum_context_of_one_is_allowed() -> None:
    assert replace(_route(), min_context=1).min_context == 1


@pytest.mark.parametrize(
    "build",
    [
        lambda: RunSupersede("", 0),
        lambda: RouteCandidate("", 1),
        lambda: replace(_route(), caller=""),
    ],
)
def test_empty_texts_are_refused(build: Callable[[], Any]) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        build()


def test_route_request_candidates_are_unique() -> None:
    twice = (RouteCandidate("claudeloop", 1), RouteCandidate("claudeloop", 2))
    with pytest.raises(ValueError, match="RouteRequest.candidates repeats engine claudeloop"):
        replace(_route(), candidates=twice)


def test_run_request_cwd_must_be_absolute() -> None:
    with pytest.raises(ValueError, match="RunRequest.cwd must be absolute, got 'work/repo'"):
        replace(_request(), cwd="work/repo")


def test_run_routed_names_engine_and_seat_exactly_when_routed() -> None:
    assert _routed().seat == "claudeloop"
    with pytest.raises(ValueError, match="both set exactly when status is routed"):
        replace(_routed(), seat=None)
    with pytest.raises(ValueError, match="both set exactly when status is routed"):
        replace(_routed(), status=RouteStatus.UNROUTABLE)
    unrouted = replace(_routed(), status=RouteStatus.UNROUTABLE, engine_id=None, seat=None)
    assert unrouted.engine_id is None
    dead = replace(_routed(), status=RouteStatus.DEAD_LETTERED, engine_id=None, seat="x")
    assert dead.seat == "x"


def test_run_control_rules() -> None:
    job = RunSupersede("job", 2)
    C = RunControlCommand
    assert RunControl(None, C.SUPERSEDE, None, job).supersedes is job
    with pytest.raises(ValueError, match="required and RunControl.run_id must be None"):
        RunControl(ID, C.SUPERSEDE, None, job)
    with pytest.raises(ValueError, match="required and RunControl.run_id must be None"):
        RunControl(None, C.SUPERSEDE, None, None)
    assert RunControl(ID, C.STOP, None, None).run_id == ID
    with pytest.raises(ValueError, match="run_id is required and RunControl.supersedes must be"):
        RunControl(None, C.STOP, None, None)
    with pytest.raises(ValueError, match="run_id is required and RunControl.supersedes must be"):
        RunControl(ID, C.WIND_DOWN, None, job)
    with pytest.raises(ValueError, match="RunControl.text must not be empty for prompt-now"):
        RunControl(ID, C.PROMPT_NOW, "", None)
    assert RunControl(ID, C.PROMPT_AT_BREAK, "hi", None).text == "hi"


def test_no_message_carries_a_capacity_or_completion_field() -> None:
    forbidden = {"resets_at", "capacity", "capacity_state", "credits", "complete", "success"}
    classes = (
        RunSupersede,
        RouteCandidate,
        RouteRequest,
        RunRouted,
        RunRequest,
        RunAccepted,
        RunProgress,
        RunResult,
        RunControl,
    )
    for cls in classes:
        assert not {f.name for f in dataclasses.fields(cls)} & forbidden, cls
    assert {f.name for f in fields(RunResult)} == {
        "run_id",
        "status",
        "exit_code",
        "meta_status",
        "started_at",
        "finished_at",
        "detail",
        "stdout",
        "stderr",
        "cached_at",
    }


def test_messages_are_frozen() -> None:
    with pytest.raises(FrozenInstanceError):
        _result().detail = "x"  # type: ignore[misc]


def test_queue_names() -> None:
    names = RunQueueNames()
    loop = Loop.SOVEREIGNLOOP
    assert names.prefix == "vibey"
    assert names.runs_exchange() == "vibey.runs"
    assert names.dead_exchange() == "vibey.runs.dlx"
    assert names.control_exchange() == "vibey.runs.control"
    assert names.intake_queue(loop) == "vibey.runs.sovereignloop"
    assert names.intake_key(loop) == "sovereignloop"
    assert names.seat_queue(loop, "gpt-oss-20b") == "vibey.runs.sovereignloop.gpt-oss-20b"
    assert names.seat_key(loop, "gpt-oss-20b") == "sovereignloop.gpt-oss-20b"
    assert names.probe_queue(loop) == "vibey.runs.sovereignloop.probe"
    assert names.probe_key(loop) == "sovereignloop.probe"
    assert names.intake_dead_queue(loop) == "vibey.runs.sovereignloop.dead"
    assert (
        names.seat_dead_queue(Loop.PAIDLOOP, "claudeloop") == "vibey.runs.paidloop.claudeloop.dead"
    )
    assert names.control_keys(Loop.PAIDLOOP) == ("paidloop", "all")
    assert RunQueueNames("acme").intake_queue(loop) == "acme.runs.sovereignloop"


def test_seat_names_are_validated() -> None:
    names = RunQueueNames()
    for good in ("claudeloop", "gpt-oss-20b", "vscode-paid.gpt-5-mini"):
        assert names.seat_key(Loop.PAIDLOOP, good) == f"paidloop.{good}"
    for bad in ("gpt-oss:20b", "a.b.c", "Upper", ""):
        with pytest.raises(ValueError, match="is not a seat name"):
            names.seat_key(Loop.PAIDLOOP, bad)
    for reserved in ("probe", "dead"):
        with pytest.raises(ValueError, match="is reserved"):
            names.seat_key(Loop.PAIDLOOP, reserved)


def test_queue_arguments_are_the_quorum_set() -> None:
    assert RunQueueNames().queue_arguments(
        dead_key="paidloop.claudeloop", delivery_limit=3, consumer_timeout_seconds=21600
    ) == {
        "x-queue-type": "quorum",
        "x-delivery-limit": 3,
        "x-dead-letter-exchange": "vibey.runs.dlx",
        "x-dead-letter-routing-key": "paidloop.claudeloop",
        "x-dead-letter-strategy": "at-least-once",
        "x-overflow": "reject-publish",
        "x-consumer-timeout": 21600000,
    }


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(RunProtocol.run_queue_names(), RunQueueNamesInterface)
    assert isinstance(_route(), RouteRequest)
    assert isinstance(_routed(), RunRouted)
    assert isinstance(_request(), RunRequest)
    assert isinstance(_accepted(), RunAccepted)
    assert isinstance(_progress(), RunProgress)
    assert isinstance(_result(), RunResult)
    assert isinstance(_control(), RunControl)
    assert isinstance(RunSupersede("k", 0), RunSupersede)
    assert isinstance(RouteCandidate("claudeloop", 1), RouteCandidate)
    assert isinstance(RunStatus.EXITED, StringValueInterface)
