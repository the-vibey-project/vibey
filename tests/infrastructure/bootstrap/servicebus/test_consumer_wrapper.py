# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.consumer_wrapper.ConsumerWrapper.handle_message``."""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from tests.fakes.bootstrap_service_bus import FakeMessage, RecordingProcessor, RecordingReceiver
from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.models.network_error import NetworkError
from vibey.infrastructure.bootstrap.services.consumer_wrapper import ConsumerWrapper
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.validation import Validation


def _make_msg(body: Any) -> FakeMessage:
    if isinstance(body, (bytes, str)):
        return FakeMessage(body)
    return FakeMessage(json.dumps(body).encode("utf-8"))


@pytest.fixture(autouse=True)
def _reset() -> None:
    Counters._reset_counters()
    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(lambda *a: None, recipients=["ops@example.com"])


def test_completes_on_success() -> None:
    receiver, processor = RecordingReceiver(), RecordingProcessor()
    msg = _make_msg({"correlation_id": "x"})

    processed, failed = ConsumerWrapper.handle_message(receiver, msg, processor)
    assert processed is True and failed is False
    assert receiver.completed == [msg]
    assert receiver.journal == ["complete"]
    assert Counters.counter_snapshot().get("sb.completed", 0) == 1


def test_dead_letters_unrecoverable() -> None:
    receiver = RecordingReceiver()
    processor = RecordingProcessor(failure=InvalidMessageError("poison"))
    msg = _make_msg({"correlation_id": "x"})

    processed, failed = ConsumerWrapper.handle_message(receiver, msg, processor)
    assert processed is False and failed is True
    (dead,) = receiver.dead_lettered
    assert dead["reason"] == "InvalidMessageError"
    assert len(processor.notified) == 1
    assert Counters.counter_snapshot().get("sb.dead_lettered", 0) == 1


def test_abandons_transient() -> None:
    receiver = RecordingReceiver()
    processor = RecordingProcessor(failure=NetworkError("temp"))
    msg = _make_msg({"correlation_id": "x"})

    processed, failed = ConsumerWrapper.handle_message(receiver, msg, processor)
    assert processed is False and failed is True
    assert receiver.abandoned == [msg]
    assert receiver.dead_lettered == []
    assert Counters.counter_snapshot().get("sb.abandoned", 0) == 1


def test_notify_failure_called_before_dead_letter() -> None:
    journal: list[str] = []
    receiver = RecordingReceiver(journal=journal)
    processor = RecordingProcessor(failure=InvalidMessageError("poison"), journal=journal)

    ConsumerWrapper.handle_message(receiver, _make_msg({"correlation_id": "x"}), processor)
    assert journal == ["notify", "dead_letter"]


def test_notify_failure_swallows_exception() -> None:
    receiver = RecordingReceiver()
    processor = RecordingProcessor(
        failure=InvalidMessageError("poison"),
        notify_error=RuntimeError("notify_failure broke"),
    )

    # Must NOT raise; dead_letter MUST still happen
    ConsumerWrapper.handle_message(receiver, _make_msg({"correlation_id": "x"}), processor)
    assert len(receiver.dead_lettered) == 1


def test_invalid_json_dead_letters() -> None:
    receiver, processor = RecordingReceiver(), RecordingProcessor()

    processed, failed = ConsumerWrapper.handle_message(
        receiver, FakeMessage(b"not json"), processor
    )
    assert processed is False and failed is True
    (dead,) = receiver.dead_lettered
    assert dead["reason"] == "invalid_json"
    assert processor.processed == []


def test_validates_schema_before_processing() -> None:
    receiver, processor = RecordingReceiver(), RecordingProcessor()
    schema = Validation.queue_message_schema(
        required_fields=("correlation_id",), path_field="blob_path"
    )
    msg = _make_msg({"blob_path": "foo"})  # missing correlation_id

    processed, failed = ConsumerWrapper.handle_message(receiver, msg, processor, schema=schema)
    assert processed is False and failed is True
    assert processor.processed == []
    assert len(receiver.dead_lettered) == 1


def test_opens_correlation_scope_around_process(caplog: pytest.LogCaptureFixture) -> None:
    from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter

    receiver = RecordingReceiver()
    test_logger = logging.getLogger("t.sbtest")
    filt = CorrelationFilter()
    test_logger.addFilter(filt)
    try:

        def process(payload: Any) -> None:
            test_logger.info("inside process")

        processor = RecordingProcessor(on_process=process)
        msg = _make_msg({"correlation_id": "MY-CID-1234"})

        with caplog.at_level(logging.INFO, logger="t.sbtest"):
            ConsumerWrapper.handle_message(receiver, msg, processor)
        matched = [r for r in caplog.records if r.msg == "inside process"]
        seen = [r.msg for r in caplog.records]
        assert matched, f"expected 'inside process' log; got msgs: {seen}"
        assert getattr(matched[0], "correlation_id", None) == "MY-CID-1234"
    finally:
        test_logger.removeFilter(filt)


def test_records_settle_on_all_paths() -> None:
    """``record_message_settled`` must fire in every finally — success, unrecoverable, transient."""

    for case_exc in (None, InvalidMessageError("x"), NetworkError("x")):
        Heartbeat.reset_state()
        msg = _make_msg({"correlation_id": "x"})

        ConsumerWrapper.handle_message(
            RecordingReceiver(), msg, RecordingProcessor(failure=case_exc)
        )

        assert Heartbeat.metrics_snapshot()["last_sb_settle_age_seconds"] is not None
