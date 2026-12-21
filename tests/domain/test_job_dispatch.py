# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job-dispatch envelope, the job queue names and the wait-tier plan (ADR-0044)."""

import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.malformed_dispatch import MalformedDispatch
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.interfaces.job_dispatch_codec_interface import (
    JobDispatchCodecInterface,
)
from vibey.domain.engine.services.interfaces.queue_names_interface import QueueNamesInterface
from vibey.domain.engine.services.interfaces.wait_tier_plan_interface import WaitTierPlanInterface
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.domain.engine.services.job_dispatch_codec import JobDispatchCodec
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan

JOB = UUID(int=1)
PROJECT = UUID(int=2)
NOW = datetime(2026, 9, 22, 10, 0, tzinfo=UTC)


def _dispatch(**over: Any) -> JobDispatch:
    fields: dict[str, Any] = {
        "job_id": JOB,
        "project_id": PROJECT,
        "dispatch_seq": 1,
        "kind": "build",
        "not_before": NOW,
    }
    return JobDispatch(**{**fields, **over})


dispatches = st.builds(
    JobDispatch,
    job_id=st.uuids(),
    project_id=st.uuids(),
    dispatch_seq=st.integers(min_value=1, max_value=10**9),
    kind=st.text(min_size=1),
    not_before=st.datetimes(
        timezones=st.sampled_from(
            [UTC, timezone(timedelta(hours=-5)), timezone(timedelta(hours=9, minutes=30))]
        )
    ),
)


@given(dispatches)
def test_round_trip_property(dispatch: JobDispatch) -> None:
    assert (
        JobDispatch.job_dispatch_codec().decode(JobDispatch.job_dispatch_codec().encode(dispatch))
        == dispatch
    )
    assert (
        JobDispatch.job_dispatch_codec().from_bytes(
            JobDispatch.job_dispatch_codec().to_bytes(dispatch)
        )
        == dispatch
    )


def test_the_encoding_has_exactly_the_schemas_keys() -> None:
    assert JobDispatch.job_dispatch_codec().encode(_dispatch()) == {
        "schema": JobDispatch.JOB_DISPATCH_SCHEMA,
        "job_id": str(JOB),
        "project_id": str(PROJECT),
        "dispatch_seq": 1,
        "kind": "build",
        "not_before": NOW.isoformat(),
    }
    assert JobDispatch.JOB_DISPATCH_SCHEMA == "vibey.job.dispatch/1"
    assert JobDispatch.job_dispatch_codec().to_bytes(_dispatch()) == json.dumps(
        JobDispatch.job_dispatch_codec().encode(_dispatch()), sort_keys=True
    ).encode("utf-8")


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: _dispatch(dispatch_seq=0), "dispatch_seq must be at least 1"),
        (lambda: _dispatch(kind=""), "kind must not be empty"),
        (lambda: _dispatch(not_before=datetime(2026, 9, 22)), "not_before must be timezone-aware"),
    ],
)
def test_a_dispatch_refuses_each_violation(build: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        build()


def _valid() -> dict[str, object]:
    return JobDispatch.job_dispatch_codec().encode(_dispatch())


def _without(key: str) -> dict[str, object]:
    raw = _valid()
    del raw[key]
    return raw


MALFORMED = [
    ("wrong-schema", {**_valid(), "schema": "vibey.job.dispatch/2"}),
    ("missing-schema", _without("schema")),
    ("missing-key", _without("kind")),
    ("extra-key", {**_valid(), "extra": 1}),
    ("job-id-type", {**_valid(), "job_id": 1}),
    ("job-id-value", {**_valid(), "job_id": "not-a-uuid"}),
    ("project-id-value", {**_valid(), "project_id": "not-a-uuid"}),
    ("seq-type", {**_valid(), "dispatch_seq": "1"}),
    ("seq-bool", {**_valid(), "dispatch_seq": True}),
    ("seq-low", {**_valid(), "dispatch_seq": 0}),
    ("kind-type", {**_valid(), "kind": 1}),
    ("kind-empty", {**_valid(), "kind": ""}),
    ("not-before-type", {**_valid(), "not_before": 1}),
    ("not-before-value", {**_valid(), "not_before": "yesterday"}),
    ("not-before-naive", {**_valid(), "not_before": "2026-09-22T10:00:00"}),
]


@pytest.mark.parametrize("raw", [pytest.param(r, id=i) for i, r in MALFORMED])
def test_decode_rejects_each_malformation(raw: dict[str, object]) -> None:
    with pytest.raises(MalformedDispatch):
        JobDispatch.job_dispatch_codec().decode(raw)


@pytest.mark.parametrize("body", [b"not json", b"\xff\xfe", b"[]", b"null", b'{"schema": 1}'])
def test_from_bytes_rejects_each_malformed_body(body: bytes) -> None:
    with pytest.raises(MalformedDispatch):
        JobDispatch.job_dispatch_codec().from_bytes(body)


def test_malformed_dispatch_is_a_vibey_error() -> None:
    assert issubclass(MalformedDispatch, VibeyError)


def test_message_id_is_job_and_generation() -> None:
    assert _dispatch(dispatch_seq=3).message_id == f"{JOB}:3"


TABLE = [
    ("jobs_exchange", (), "{p}.jobs"),
    ("project_queue", (PROJECT,), "{p}.jobs.{pid}"),
    ("project_key", (PROJECT,), "job.{pid}"),
    ("project_bindings", (PROJECT,), ("job.{pid}", "*.job.{pid}")),
    ("wait_exchange", (), "{p}.jobs.wait"),
    ("wait_queue", (120,), "{p}.jobs.wait.w2m"),
    ("wait_key", (120, PROJECT), "w2m.job.{pid}"),
    ("wait_binding", (120,), "w2m.#"),
    ("dead_exchange", (), "{p}.jobs.dlx"),
    ("dead_queue", (), "{p}.jobs.dead"),
]


@pytest.mark.parametrize("prefix", ["vibey", "acme"])
@pytest.mark.parametrize(("method", "args", "expected"), TABLE)
def test_queue_names_table(prefix: str, method: str, args: tuple[Any, ...], expected: Any) -> None:
    names = QueueNames(prefix) if prefix != "vibey" else QueueNames()

    def fill(text: str) -> str:
        return text.format(p=prefix, pid=PROJECT)

    want = tuple(map(fill, expected)) if isinstance(expected, tuple) else fill(expected)
    assert getattr(names, method)(*args) == want


def test_queue_names_has_no_run_topology() -> None:
    public = {name for name in dir(QueueNames) if not name.startswith("_")}
    assert public == {method for method, _, _ in TABLE}


@pytest.mark.parametrize(
    ("seconds", "label"),
    [
        (1, "1s"),
        (59, "59s"),
        (60, "1m"),
        (90, "90s"),
        (120, "2m"),
        (3600, "1h"),
        (5400, "5400s"),
        (7200, "2h"),
    ],
)
def test_tier_labels(seconds: int, label: str) -> None:
    assert QueueNames().wait_binding(seconds) == f"w{label}.#"


@pytest.mark.parametrize("tiers", [(), (0,), (-5, 10), (10, 10), (30, 10)])
def test_wait_plan_validation(tiers: tuple[int, ...]) -> None:
    with pytest.raises(ValueError):
        WaitTierPlan(tiers)


def test_choose_picks_the_largest_tier_that_fits() -> None:
    plan = WaitTierPlan((10, 60, 600))
    assert plan.tiers_seconds == (10, 60, 600)
    assert plan.choose(timedelta(seconds=0)) is None
    assert plan.choose(timedelta(seconds=-5)) is None
    assert plan.choose(timedelta(seconds=3)) == 10
    assert plan.choose(timedelta(seconds=60)) == 60
    assert plan.choose(timedelta(seconds=599)) == 60
    assert plan.choose(timedelta(days=1)) == 600


@given(
    st.lists(st.integers(min_value=1, max_value=10**6), min_size=1, unique=True).map(sorted),
    st.integers(min_value=-1000, max_value=10**7),
)
def test_choose_property(tiers: list[int], seconds: int) -> None:
    plan = WaitTierPlan(tiers)
    chosen = plan.choose(timedelta(seconds=seconds))
    if seconds <= 0:
        assert chosen is None
        return
    assert chosen in tiers
    assert chosen is not None
    assert chosen <= seconds or chosen == tiers[0]


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(JobDispatch.job_dispatch_codec(), JobDispatchCodecInterface)
    assert isinstance(JobDispatchCodec(), JobDispatchCodecInterface)
    assert isinstance(QueueNames(), QueueNamesInterface)
    assert isinstance(WaitTierPlan((1,)), WaitTierPlanInterface)
