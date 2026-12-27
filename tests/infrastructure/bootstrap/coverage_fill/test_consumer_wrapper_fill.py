# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`handle_message` under adverse conditions: odd bodies, lost locks, broken alerting.

Every branch here ends the same way — the message is settled exactly once and
``record_message_settled`` runs — because a consumer that stops settling stalls the
queue, which is worse than any single bad message.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from tests.fakes.bootstrap_service_bus import (
    FakeMessage,
    RecordingLockRenewer,
    RecordingProcessor,
    RecordingReceiver,
    UnreadableBodyMessage,
    broken_alerting,
)
from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.models.network_error import NetworkError
from vibey.infrastructure.bootstrap.services.consumer_wrapper import ConsumerWrapper
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher


@pytest.fixture(autouse=True)
def reset():
    Counters._reset_counters()
    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(lambda *a: None, recipients=["ops@example.com"])
    yield
    Dispatcher.reset_state()


def message(body: Any) -> FakeMessage:
    return FakeMessage(body)


# ── body extraction ────────────────────────────────────────────────────────


def test_a_body_property_that_raises_yields_no_body():
    assert ConsumerWrapper._msg_body(UnreadableBodyMessage()) is None


def test_a_generator_body_is_joined_into_bytes():
    assert ConsumerWrapper._msg_body(message(iter([b"{", b'"a":1', b"}"]))) == b'{"a":1}'


def test_a_generator_body_that_fails_mid_iteration_yields_no_body():
    def explode():
        yield b"{"
        raise RuntimeError("connection dropped mid-frame")

    assert ConsumerWrapper._msg_body(message(explode())) is None


def test_a_string_body_is_parsed_as_json():
    receiver, processor = RecordingReceiver(), RecordingProcessor()
    assert ConsumerWrapper.handle_message(
        receiver, message('{"correlation_id": "x"}'), processor
    ) == (True, False)
    assert processor.processed == [{"correlation_id": "x"}]


def test_a_body_of_an_unusable_type_is_dead_lettered():
    receiver, processor = RecordingReceiver(), RecordingProcessor()
    assert ConsumerWrapper.handle_message(receiver, message(None), processor) == (False, True)
    assert receiver.dead_lettered[0]["reason"] == "invalid_json"
    assert Counters.counter_snapshot()["sb.dead_lettered"] == 1


# ── settling ───────────────────────────────────────────────────────────────


def test_an_unknown_settle_action_is_logged_rather_than_raised(caplog):
    with caplog.at_level(logging.WARNING):
        ConsumerWrapper._settle(RecordingReceiver(), message(b"{}"), action="teleport")
    assert "lock likely lost" in caplog.text


def test_a_settle_failure_survives_alerting_that_is_also_broken(caplog):
    receiver = RecordingReceiver(failure=RuntimeError("message lock lost"))
    with caplog.at_level(logging.WARNING):
        ConsumerWrapper._settle(
            receiver, message(b"{}"), action="complete", alert=broken_alerting
        )  # must not raise
    assert "lock likely lost" in caplog.text


# ── lock renewal ───────────────────────────────────────────────────────────


def test_a_lock_renewer_that_will_not_register_does_not_stop_processing(caplog):
    renewer = RecordingLockRenewer(register_error=RuntimeError("receiver already closed"))

    with caplog.at_level(logging.WARNING):
        result = ConsumerWrapper.handle_message(
            RecordingReceiver(),
            message(b'{"correlation_id": "x"}'),
            RecordingProcessor(),
            lock_renewer=renewer,
        )
    assert result == (True, False)
    assert "lock_renewer registration failed" in caplog.text


def test_the_lock_renewer_is_closed_even_when_closing_it_fails():
    renewer = RecordingLockRenewer(close_error=RuntimeError("already closed"))

    assert ConsumerWrapper.handle_message(
        RecordingReceiver(), message(b"{}"), RecordingProcessor(), lock_renewer=renewer
    ) == (True, False)
    assert renewer.closed == 1


def test_a_registered_lock_renewer_gets_a_long_renewal_window():
    renewer = RecordingLockRenewer()
    ConsumerWrapper.handle_message(
        RecordingReceiver(), message(b"{}"), RecordingProcessor(), lock_renewer=renewer
    )
    assert renewer.registered[0]["max_lock_renewal_duration"] == 3600


# ── correlation ────────────────────────────────────────────────────────────


def test_extra_correlation_fields_are_bound_only_when_they_are_non_empty_strings():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "inside", None, None)

    def capture(payload):
        CorrelationFilter().filter(record)

    body = json.dumps(
        {"correlation_id": "cid-1", "tenant": "acme", "empty": "", "numeric": 7}
    ).encode()

    ConsumerWrapper.handle_message(
        RecordingReceiver(),
        message(body),
        RecordingProcessor(on_process=capture),
        extra_correlation_fields=("tenant", "empty", "numeric", "absent"),
    )

    assert getattr(record, "correlation_id", None) == "cid-1"
    assert getattr(record, "tenant", None) == "acme"
    assert getattr(record, "empty", None) in (None, "-")
    assert getattr(record, "numeric", None) in (None, "-")


# ── failure paths with broken alerting ─────────────────────────────────────


def test_a_dead_letter_still_happens_when_alerting_is_broken():
    receiver = RecordingReceiver()
    processor = RecordingProcessor(failure=InvalidMessageError("permanently bad payload"))

    assert ConsumerWrapper.handle_message(
        receiver, message(b"{}"), processor, alert=broken_alerting
    ) == (False, True)
    assert len(receiver.dead_lettered) == 1
    assert Counters.counter_snapshot()["sb.dead_lettered"] == 1


def test_an_abandon_still_happens_when_alerting_is_broken():
    receiver = RecordingReceiver()
    processor = RecordingProcessor(failure=NetworkError("the database blinked"))

    assert ConsumerWrapper.handle_message(
        receiver, message(b"{}"), processor, alert=broken_alerting
    ) == (False, True)
    assert len(receiver.abandoned) == 1
    assert Counters.counter_snapshot()["sb.abandoned"] == 1
