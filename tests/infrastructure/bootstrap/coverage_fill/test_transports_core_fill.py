# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The buffered-shipper base, the registry, and the file/sumologic transports.

`_BufferedShipper` is the shared spine of every transport, so its guarantee — that a
handler which cannot ship still cannot raise into the caller — is worth testing directly
rather than only through its subclasses.
"""

from __future__ import annotations

import logging
import sys

import pytest

from tests.fakes.application_bootstrap import InMemoryTelemetryManager
from tests.fakes.bootstrap_transports import RecordingHttpSession
from vibey.infrastructure.bootstrap.controllers._counting_file_handler import _CountingFileHandler
from vibey.infrastructure.bootstrap.controllers.sumo_logic_handler import SumoLogicHandler
from vibey.infrastructure.bootstrap.models.ship_result import ShipResult
from vibey.infrastructure.bootstrap.services._buffered_shipper import _BufferedShipper
from vibey.infrastructure.bootstrap.services.builtins import Builtins
from vibey.infrastructure.bootstrap.services.transports import Transports


def record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


class Shipper(_BufferedShipper):
    """A shipper that records what it was asked to send, and can be told to fail."""

    _THREAD_NAME = "test-shipper"

    def __init__(self, **kw):
        kw.setdefault("counter_prefix", "test")
        kw.setdefault("flush_interval", 3600.0)
        super().__init__(**kw)
        self.shipped: list[list[str]] = []
        self.ship_error: Exception | None = None
        self.close_error: Exception | None = None

    def _ship(self, batch):
        if self.ship_error:
            raise self.ship_error
        self.shipped.append(batch)
        return ShipResult(ok=True, count=len(batch))

    def _on_close(self):
        if self.close_error:
            raise self.close_error


# ═════════════════════════════════════════════════════ _BufferedShipper


class RaisingFormatter(logging.Formatter):
    def format(self, record):
        raise RuntimeError("bad formatter")


def test_a_record_the_formatter_rejects_is_handled_not_raised(capsys):
    h = Shipper()
    try:
        h.setFormatter(RaisingFormatter())
        h.emit(record())
        assert "bad formatter" in capsys.readouterr().err
        assert not h._buffer
    finally:
        h.close()


def test_an_explicit_flush_swallows_a_shipping_failure():
    h = Shipper()
    try:
        h.emit(record())
        h.ship_error = RuntimeError("endpoint down")
        assert h.flush() is None  # must not raise
    finally:
        h.ship_error = None
        h.close()


def test_close_survives_a_final_drain_that_fails_and_still_runs_on_close():
    h = Shipper()
    h.emit(record())
    h.ship_error = RuntimeError("endpoint down")
    h.close()  # must not raise
    assert h._closed


def test_close_survives_its_own_on_close_hook_failing():
    h = Shipper()
    h.close_error = RuntimeError("resource already released")
    assert h.close() is None  # must not raise


class Incomparable:
    """What `atexit.unregister` compares against; comparing it raises."""

    def __eq__(self, other: object) -> bool:
        raise RuntimeError("gone")

    __hash__ = object.__hash__


def test_close_survives_an_atexit_hook_that_cannot_be_unregistered():
    h = Shipper()
    h._atexit_ref = Incomparable()
    assert h.close() is None  # must not raise


def test_close_is_idempotent():
    h = Shipper()
    h.close()
    assert h.close() is None  # the second call returns immediately


def test_the_background_loop_survives_a_shipping_failure():
    h = Shipper(flush_interval=0.1)
    try:
        h.ship_error = RuntimeError("endpoint down")
        h.emit(record())
        h._flush_now.set()
        # The thread must still be alive after swallowing the failure.
        h._flush_thread.join(timeout=1.0)
        assert h._flush_thread.is_alive()
    finally:
        h.ship_error = None
        h.close()


# ═════════════════════════════════════════════════════════════ registry


@pytest.fixture
def clean_registry():
    Transports._reset_transports()
    yield
    Transports._reset_transports()


class CountingCloseHandler(logging.NullHandler):
    def __init__(self, close_error: Exception | None = None) -> None:
        super().__init__()
        self.close_error = close_error
        self.closes = 0

    def close(self) -> None:
        self.closes += 1
        if self.close_error is not None:
            raise self.close_error
        super().close()


def test_re_registering_a_live_transport_disables_the_running_one(clean_registry):
    first = CountingCloseHandler()
    Transports.register_transport("t", lambda: first)
    assert Transports.enable_transport("t")

    Transports.register_transport("t", CountingCloseHandler, replace=True)
    assert first.closes == 1
    assert "t" not in Transports._active


def test_a_factory_that_raises_leaves_the_transport_disabled(clean_registry, caplog):
    def refuse() -> logging.Handler:
        raise RuntimeError("no credentials")

    Transports.register_transport("t", refuse)
    with caplog.at_level(logging.DEBUG):
        assert Transports.enable_transport("t") is False
    assert "factory raised" in caplog.text
    assert "t" not in Transports._active


def test_disabling_a_transport_whose_handler_will_not_close_still_removes_it(clean_registry):
    handler = CountingCloseHandler(close_error=RuntimeError("already closed"))
    Transports.register_transport("t", lambda: handler)
    Transports.enable_transport("t")

    assert Transports.disable_transport("t") is True
    assert "t" not in Transports._active
    handler.close_error = None


# ═══════════════════════════════════════════════════ app-insights builtin


def test_app_insights_is_skipped_when_the_telemetry_module_is_unavailable(monkeypatch):
    monkeypatch.setitem(
        sys.modules, "vibey.infrastructure.bootstrap.services.telemetry_manager", None
    )
    assert Builtins.make_app_insights_handler() is None


def test_app_insights_is_skipped_when_telemetry_flag_is_off():
    manager = InMemoryTelemetryManager()
    assert Builtins.make_app_insights_handler(manager, available=False) is None
    assert manager.configurations == []


class RejectingTelemetryManager(InMemoryTelemetryManager):
    def configure(
        self, connection_string: str | None = None, allow_reconfigure: bool = False
    ) -> bool:
        raise RuntimeError("connection string rejected")


def test_app_insights_is_skipped_when_configuring_it_raises():
    manager = RejectingTelemetryManager()
    assert Builtins.make_app_insights_handler(manager, available=True) is None


def test_app_insights_yields_nothing_when_otel_attaches_no_handler():
    # configure() succeeded but added nothing to root: a soft no-op, not a failure.
    manager = InMemoryTelemetryManager()
    assert Builtins.make_app_insights_handler(manager, available=True) is None
    assert manager.configurations == [None]


# ═════════════════════════════════════════════════════════════════ file


class BrokenHandler(logging.Handler):
    """Fails on every call the wrapper forwards to it."""

    def handleError(self, record):
        raise RuntimeError("stderr is closed")

    def flush(self):
        raise RuntimeError("disk full")

    def close(self):
        raise RuntimeError("already closed")


def test_the_file_wrapper_survives_an_inner_handler_that_fails_on_every_call():
    handler = _CountingFileHandler(BrokenHandler())

    handler.handleError(record())  # must not raise
    handler.flush()  # must not raise
    assert handler.close() is None  # must not raise


def test_a_log_path_that_cannot_be_opened_disables_the_file_transport(
    monkeypatch, caplog, tmp_path
):
    (tmp_path / "app.log").mkdir()
    monkeypatch.setenv("FILE_LOG_PATH", str(tmp_path / "app.log"))
    with caplog.at_level(logging.WARNING):
        assert _CountingFileHandler.make_file_handler() is None
    assert "could not open log file" in caplog.text


def test_a_filesystem_that_refuses_chmod_does_not_disable_the_transport(monkeypatch, tmp_path):
    def refuse(path: str, mode: int) -> None:
        raise OSError("unsupported")

    monkeypatch.setenv("FILE_LOG_PATH", str(tmp_path / "app.log"))
    handler = _CountingFileHandler.make_file_handler(chmod=refuse)
    assert handler is not None
    handler.close()


def test_time_based_rotation_is_selected_by_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("FILE_LOG_PATH", str(tmp_path / "app.log"))
    monkeypatch.setenv("FILE_LOG_ROTATION", "time")
    monkeypatch.setenv("FILE_LOG_WHEN", "H")
    handler = _CountingFileHandler.make_file_handler()
    try:
        assert isinstance(handler._inner, logging.handlers.TimedRotatingFileHandler)
        assert handler._inner.when == "H"
    finally:
        handler.close()


# ════════════════════════════════════════════════════════════ sumologic


def sumo(session: RecordingHttpSession) -> SumoLogicHandler:
    return SumoLogicHandler(
        endpoint_url="https://collect.example.com",
        flush_interval=3600.0,
        session_factory=session,
    )


def test_closing_sumologic_survives_a_session_that_will_not_close():
    session = RecordingHttpSession(close_error=RuntimeError("socket already gone"))
    sumo(session).close()  # must not raise
    assert session.closed == 1


def test_sumologic_ships_nothing_for_an_empty_batch():
    session = RecordingHttpSession()
    h = sumo(session)
    try:
        assert h._ship([]).count == 0
        assert session.posts == []
    finally:
        h.close()


@pytest.mark.parametrize(
    "resolver, default, expected",
    [
        (SumoLogicHandler._int_env, 200, 200),
        (SumoLogicHandler._float_env, 5.0, 5.0),
    ],
)
def test_sumologic_env_helpers_fall_back_on_junk(monkeypatch, resolver, default, expected):
    monkeypatch.setenv("SUMO_X", "junk")
    assert resolver("SUMO_X", default) == expected


class BrittleShipper(Shipper):
    """A shipper whose own buffer handling is broken — the case the outer guards exist for.

    `_drain_and_ship` already absorbs anything `_ship` throws, so the only way to reach
    the guards around it is for the drain machinery itself to fail.
    """

    _THREAD_NAME = "brittle-shipper"

    def _take_batch(self):
        raise RuntimeError("the buffer is corrupt")


def test_flush_survives_a_drain_that_cannot_even_read_the_buffer():
    h = BrittleShipper()
    try:
        assert h.flush() is None  # must not raise
    finally:
        h.close()  # nor must this


def test_the_background_loop_survives_a_drain_that_cannot_read_the_buffer():
    h = BrittleShipper(flush_interval=0.1)
    try:
        h._flush_now.set()
        h._flush_thread.join(timeout=1.0)
        assert h._flush_thread.is_alive()  # it looped, swallowed, and kept going
    finally:
        h.close()
