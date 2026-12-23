# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One validated request, run on its adapter with an exact outcome (ADR-0047 §6, §8)."""

from __future__ import annotations

import asyncio
import urllib.error
from collections.abc import Mapping
from datetime import timedelta

import pytest

from tests.fakes.http import InMemoryHttpServer
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.engine.services.in_memory_secrets import InMemorySecrets
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_operation_handler_interface import (
    SurfaceOperationHandlerInterface,
)
from vibey.infrastructure.engine.services.plane_tracker_adapter import PlaneTrackerAdapter
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)


class Sleeps:
    """A sleep that only writes down how long it was asked to wait."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


class Docs:
    """A docs port that raises what it is told to, then succeeds."""

    def __init__(self, *errors: BaseException) -> None:
        self.errors = list(errors)
        self.calls = 0

    async def create_page(
        self, title: str, content: str, *, idempotency_key: str | None = None
    ) -> str:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return "7"


class Config:
    """A config store that stores, then loses the answer."""

    def __init__(self, stored: str | None = None, *, error: Exception | None = None) -> None:
        self.stored = stored
        self.error = error or RuntimeError("the answer was lost")
        self.reads = 0

    async def create_config(self, key: str, value: str) -> None:
        if self.stored is None:
            self.stored = value
        raise self.error

    async def get_config(self, key: str) -> str:
        self.reads += 1
        if self.stored == "unreadable":
            raise RuntimeError("readback failed")
        assert self.stored is not None
        return self.stored


class Silent:
    """A secrets port that never answers."""

    async def get_secret(self, key: str) -> str:
        await asyncio.Event().wait()
        return "never"


class Wrong:
    """A port that breaks its own contract."""

    async def get_secret(self, key: str) -> int:
        return 7


def _handler(
    adapter: object,
    *,
    settings: SurfacesConfig | None = None,
    clock: FakeClock | None = None,
    sleep: Sleeps | None = None,
) -> SurfaceOperationHandler:
    return SurfaceOperationHandler(
        adapter=adapter,
        settings=settings or SurfacesConfig(),
        clock=clock or FakeClock(),
        sleep=sleep or Sleeps(),
    )


def _request(
    surface: SurfaceName, operation: str, args: Mapping[str, object], op_id: str = "op-1"
) -> SurfaceRequest:
    now = FakeClock().now()
    return SurfaceRequest(
        request_id="r-1",
        op_id=op_id,
        surface=surface,
        operation=operation,
        args=args,
        requested_at=now,
        start_by=now + timedelta(seconds=30),
        caller=SurfaceCaller("test:0", None, None),
    )


TICKET = _request(SurfaceName.TRACKER, "create_ticket", {"title": "t", "description": "d"})
PAGE = _request(SurfaceName.DOCS, "create_page", {"title": "t", "content": "c"})
SECRET = _request(SurfaceName.SECRETS, "get_secret", {"key": "k"})
CONFIG = _request(SurfaceName.CONFIGURATION, "create_config", {"key": "k", "value": "v"})


def test_handler_satisfies_its_interfaces() -> None:
    handler = _handler(InMemoryTracker())

    assert isinstance(handler, SurfaceOperationHandlerInterface)
    assert isinstance(handler, SurfaceExecutorInterface)


async def test_a_request_past_start_by_expires_without_a_call() -> None:
    tracker, clock = InMemoryTracker(), FakeClock()
    clock.advance(timedelta(seconds=31))

    outcome = await _handler(tracker, clock=clock).execute(TICKET)

    assert (outcome.status, outcome.dead_reason) == (ReplyStatus.EXPIRED, DeadLetterReason.EXPIRED)
    assert outcome.detail == f"not started: its start_by {TICKET.start_by.isoformat()} had passed"
    assert (outcome.attempts, outcome.started_at, outcome.finished_at) == (0, None, clock.now())
    assert tracker.tickets == {}


async def test_native_operations_pass_the_op_id_as_the_key() -> None:
    tracker, clock = InMemoryTracker(), FakeClock()
    handler = _handler(tracker, clock=clock)

    first, again = await handler.execute(TICKET), await handler.execute(TICKET)

    assert (first.status, first.result, first.attempts) == (ReplyStatus.OK, "TICKET-1", 1)
    assert again.result == first.result and len(tracker.tickets) == 1
    assert first.started_at == first.finished_at == clock.now()
    assert first.dead_reason is None


async def test_overwrite_retries_a_503_then_succeeds() -> None:
    server, sleep = InMemoryHttpServer(), Sleeps()
    url = "https://plane.test/api/v1/workspaces/ws/projects/p1/work-items/"
    server.route("POST", url, status=503)
    server.route("POST", url, status=201, body={"id": "iss-1"})
    plane = PlaneTrackerAdapter(
        url="https://plane.test", token="t", workspace_slug="ws", project_id="p1", opener=server
    )

    outcome = await _handler(plane, sleep=sleep).execute(TICKET)

    assert (outcome.status, outcome.result, outcome.attempts) == (ReplyStatus.OK, "iss-1", 2)
    assert sleep.waits == [1]


async def test_retries_that_run_out_are_an_error() -> None:
    errors = (ConnectionRefusedError("no"),) * 4
    docs = Docs(*errors)

    outcome = await _handler(docs).execute(PAGE)

    assert (outcome.status, outcome.dead_reason, outcome.attempts) == (
        ReplyStatus.ERROR,
        DeadLetterReason.RETRIES_EXHAUSTED,
        4,
    )
    assert outcome.detail == "ConnectionRefusedError: no"


async def test_reads_are_never_retried() -> None:
    class Down:
        async def get_secret(self, key: str) -> str:
            raise ConnectionResetError("reset")

    outcome = await _handler(Down()).execute(SECRET)

    assert (outcome.status, outcome.dead_reason, outcome.attempts) == (
        ReplyStatus.ERROR,
        DeadLetterReason.FAILED,
        1,
    )


async def test_not_found_is_an_answer() -> None:
    outcome = await _handler(InMemorySecrets()).execute(SECRET)

    assert (outcome.status, outcome.dead_reason) == (ReplyStatus.NOT_FOUND, None)
    assert "not found" in outcome.detail


async def test_guarded_timeout_parks_with_outcome_unknown() -> None:
    docs = Docs(TimeoutError())

    outcome = await _handler(docs).execute(PAGE)

    assert (outcome.status, outcome.dead_reason, docs.calls) == (
        ReplyStatus.PARKED,
        DeadLetterReason.OUTCOME_UNKNOWN,
        1,
    )
    assert outcome.detail == "timed out after 60s; it may still apply"


async def test_guarded_connection_refused_is_retried() -> None:
    docs = Docs(urllib.error.URLError(ConnectionRefusedError()))

    outcome = await _handler(docs).execute(PAGE)

    assert (outcome.status, outcome.result, outcome.attempts) == (ReplyStatus.OK, "7", 2)


async def test_create_config_readback_turns_a_replay_into_success() -> None:
    outcome = await _handler(Config()).execute(CONFIG)

    assert (outcome.status, outcome.replayed, outcome.result) == (ReplyStatus.OK, True, None)
    assert outcome.detail == "replayed create: the stored value already matches"
    assert outcome.dead_reason is None


@pytest.mark.parametrize("stored", ["another value", "unreadable"])
async def test_a_readback_that_does_not_match_keeps_the_original_failure(stored: str) -> None:
    outcome = await _handler(Config(stored)).execute(CONFIG)

    assert (outcome.status, outcome.replayed) == (ReplyStatus.ERROR, False)
    assert outcome.detail == "RuntimeError: the answer was lost"


async def test_a_create_that_reports_not_found_is_not_read_back() -> None:
    config = Config("v", error=KeyError("mount"))

    outcome = await _handler(config).execute(CONFIG)

    assert (outcome.status, config.reads) == (ReplyStatus.NOT_FOUND, 0)


async def test_the_operation_bound_reports_it_may_still_apply() -> None:
    settings = SurfacesConfig(operation_timeout_seconds=1, retry_backoff_seconds=())

    outcome = await _handler(Silent(), settings=settings).execute(SECRET)

    assert (outcome.status, outcome.attempts) == (ReplyStatus.ERROR, 1)
    assert outcome.detail == "timed out after 1s; it may still apply"


async def test_bad_arguments_are_rejected_as_malformed() -> None:
    tracker = InMemoryTracker()
    request = _request(SurfaceName.TRACKER, "create_ticket", {"title": 1, "description": "d"})

    outcome = await _handler(tracker).execute(request)

    assert (outcome.status, outcome.dead_reason) == (
        ReplyStatus.REJECTED,
        DeadLetterReason.MALFORMED,
    )
    assert "title" in outcome.detail and tracker.tickets == {}


async def test_a_result_the_port_does_not_allow_is_an_error_not_a_crash() -> None:
    outcome = await _handler(Wrong()).execute(SECRET)

    assert (outcome.status, outcome.dead_reason, outcome.attempts) == (
        ReplyStatus.ERROR,
        DeadLetterReason.FAILED,
        1,
    )
    assert "must be a string" in outcome.detail


async def test_ping_is_not_the_handlers() -> None:
    with pytest.raises(ValueError, match="_ping"):
        await _handler(InMemoryTracker()).execute(_request(SurfaceName.TRACKER, "_ping", {}))
