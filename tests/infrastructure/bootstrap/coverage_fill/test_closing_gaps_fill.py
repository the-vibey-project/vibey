# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The closing set: bootstrap logging, DB helpers, the outbox, and rendering variants.

Nothing exotic left — these are the last untaken branches, mostly "the optional path"
and "the failure path" of helpers that already have their happy path covered.
"""

from __future__ import annotations

import asyncio
import json
import logging
from types import SimpleNamespace

import pytest

from tests.fakes.bootstrap_clients import InMemoryEmailClient, RecordingSqlSession
from vibey.infrastructure.bootstrap.repositories.db import Db
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox
from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger
from vibey.infrastructure.bootstrap.services.bootstrap_logging import BootstrapLogging
from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.services_extra_fields_formatter import (
    ServicesExtraFieldsFormatter,
)
from vibey.infrastructure.bootstrap.services.templates import Templates


@pytest.fixture(autouse=True)
def counters():
    Counters._reset_counters()


# ═══════════════════════════════════════════════════ bootstrap logging


def test_extra_fields_that_will_not_serialise_are_still_rendered():
    record = logging.LogRecord("svc", logging.INFO, __file__, 1, "hello", None, None)
    record.tenant = {("acme", 1): "a key JSON cannot write"}  # type: ignore[attr-defined]
    rendered = ServicesExtraFieldsFormatter("%(message)s").format(record)
    assert rendered.startswith("hello | ")
    assert "acme" in rendered


@pytest.fixture
def unconfigured_bootstrap():
    """Bootstrap logging as a fresh process has it: not yet configured."""
    configured = BootstrapLogger._configured
    BootstrapLogger._configured = False
    yield
    BootstrapLogger._configured = configured


def test_bootstrap_logging_installs_a_handler_when_root_has_none(unconfigured_bootstrap):
    root = logging.getLogger()
    saved = list(root.handlers)
    root.handlers.clear()
    try:
        BootstrapLogger.configure_bootstrap_logging()
        assert root.handlers
        assert isinstance(root.handlers[0].formatter, ServicesExtraFieldsFormatter)
    finally:
        root.handlers[:] = saved


def test_the_convenience_wrapper_configures_bootstrap_logging(unconfigured_bootstrap):
    BootstrapLogging.ensure_bootstrap_logging()
    assert BootstrapLogger.is_bootstrap_configured() is True


def test_the_module_self_configures_inside_an_azure_functions_worker(
    monkeypatch, unconfigured_bootstrap
):
    """Under the Functions worker the module configures logging on import, so a host
    that logs before the app calls anything still gets formatted records."""
    import importlib
    import sys

    from vibey.infrastructure.bootstrap.services.bootstrap_logger import BootstrapLogger

    monkeypatch.setenv("FUNCTIONS_WORKER_RUNTIME", "python")
    saved_module = sys.modules.pop("vibey.infrastructure.bootstrap.services.bootstrap_logging")
    root = logging.getLogger()
    saved_handlers = list(root.handlers)
    try:
        importlib.import_module("vibey.infrastructure.bootstrap.services.bootstrap_logging")
        # The flag was reset above, so it reflects only this import.
        assert BootstrapLogger.is_bootstrap_configured() is True
    finally:
        root.handlers[:] = saved_handlers
        sys.modules["vibey.infrastructure.bootstrap.services.bootstrap_logging"] = saved_module


# ═══════════════════════════════════════════════════ application bootstrap


def test_a_bootstrap_whose_phases_all_pass_but_leave_no_repository_is_an_error():
    from vibey.infrastructure.bootstrap.services.application_bootstrap import ApplicationBootstrap

    class EveryPhaseDoesNothing(ApplicationBootstrap):
        def _initialize_telemetry_from_environment(self) -> None:
            return None

        def _load_enhanced_configuration(self) -> None:
            return None

        def _upgrade_telemetry_from_config(self) -> None:
            return None

        def _finalize_configuration_loading(self) -> None:
            return None

    boot = EveryPhaseDoesNothing()
    boot.config_repository = None

    with pytest.raises(RuntimeError, match="config repository is None"):
        boot.initialize()


def test_the_telemetry_upgrade_is_skipped_without_a_repository(caplog):
    from vibey.infrastructure.bootstrap.services.application_bootstrap import ApplicationBootstrap

    boot = ApplicationBootstrap()
    boot.config_repository = None
    with caplog.at_level(logging.WARNING):
        boot._upgrade_telemetry_from_config()
    assert "skipping telemetry upgrade" in caplog.text


# ═══════════════════════════════════════════════════ correlation filter


def test_the_correlation_filter_survives_a_record_it_cannot_inspect():
    class Hostile:
        @property
        def __dict__(self):
            raise RuntimeError("record internals are unreadable")

    with CorrelationFilter.correlation_scope("cid"):
        assert CorrelationFilter().filter(Hostile()) is True


# ═══════════════════════════════════════════════════════════════ db


def test_a_server_dsn_gets_a_bounded_pool(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://host/db")
    built: list[tuple[str, dict[str, object]]] = []
    Db.create_engine_from_env(engine_builder=lambda dsn, **options: built.append((dsn, options)))
    assert built[0][0] == "postgresql://host/db"
    assert built[0][1]["pool_size"] == 5
    assert built[0][1]["max_overflow"] == 10


@pytest.fixture
def no_engine():
    """No engine built yet, and none left behind."""
    Db._reset_db()
    yield
    Db._reset_db()


def test_db_health_reports_a_database_it_cannot_reach(monkeypatch, tmp_path, no_engine):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/no-such-directory/app.db")
    result = Db.db_health()
    assert result["status"] == "error"
    assert result["latency_ms"] is None
    assert "unable to open" in result["error"]


def test_the_db_reset_is_test_only(monkeypatch):
    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError, match="test-only"):
        Db._reset_db()


def test_resetting_the_db_survives_an_engine_that_will_not_dispose(no_engine):
    class Undisposable:
        def dispose(self) -> None:
            raise RuntimeError("pool already gone")

    Db._engine = Undisposable()
    Db._reset_db()
    assert Db._engine is None


# ═══════════════════════════════════════════════════════════ outbox


def test_an_outbox_table_name_that_is_not_an_identifier_is_refused():
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        Outbox._validate_identifier("outbox; DROP TABLE users")


def test_a_send_that_fails_marks_the_row_failed_and_drains_on(caplog):
    session = RecordingSqlSession(rows=[("id-1", json.dumps({"n": 1})), ("id-2", {"n": 2})])
    delivered: list[dict[str, object]] = []

    def sender(payload: dict[str, object]) -> None:
        if payload == {"n": 1}:
            raise RuntimeError("broker refused")
        delivered.append(payload)

    with caplog.at_level(logging.WARNING):
        assert Outbox.drain_outbox(session, sender) == 1

    assert delivered == [{"n": 2}]
    failed = [params for _, params in session.executed if "error" in params]
    assert [(p["id"], p["error"]) for p in failed] == [("id-1", "broker refused")]
    assert "outbox drain failed for id-1" in caplog.text


# ═══════════════════════════════════════════════════════ async consumer


class Receiver:
    """A queue receiver that hands out `batches` once each and records settlements."""

    def __init__(self, batches: list[list[object]], stop: asyncio.Event) -> None:
        self.batches = batches
        self.stop = stop
        self.completed: list[object] = []
        self.abandoned: list[object] = []

    async def __aenter__(self) -> Receiver:
        return self

    async def __aexit__(self, *exc_info: object) -> bool:
        return False

    async def receive_messages(self, max_wait_time: float) -> list[object]:
        return self.batches.pop(0) if self.batches else []

    async def complete_message(self, message: object) -> None:
        self.completed.append(message)

    async def abandon_message(self, message: object) -> None:
        self.abandoned.append(message)


class QueueClient:
    def __init__(self, receiver: Receiver) -> None:
        self.receiver = receiver

    def get_queue_receiver(self, *args: object, **kwargs: object) -> Receiver:
        return self.receiver


async def test_a_message_received_after_the_stop_signal_is_abandoned_not_processed():
    """Shutdown mid-batch: the remaining messages go back to the broker untouched."""
    from vibey.infrastructure.bootstrap.services.async_ext import AsyncExt

    stop = asyncio.Event()
    first, second = object(), object()
    handled: list[object] = []
    receiver = Receiver([[first, second]], stop)

    async def handler(msg):
        handled.append(msg)
        stop.set()  # shut down while the batch is still being drained

    await AsyncExt.run_async_consumer(QueueClient(receiver), "q", handler, stop_event=stop)

    assert handled == [first] and receiver.completed == [first]
    assert receiver.abandoned == [second]


async def test_a_handler_that_raises_abandons_rather_than_completes():
    from vibey.infrastructure.bootstrap.services.async_ext import AsyncExt

    stop = asyncio.Event()
    message = object()

    class StopsOnAbandon(Receiver):
        async def abandon_message(self, message: object) -> None:
            await super().abandon_message(message)
            self.stop.set()

    receiver = StopsOnAbandon([[message]], stop)

    async def handler(msg):
        raise RuntimeError("handler exploded")

    await AsyncExt.run_async_consumer(QueueClient(receiver), "q", handler, stop_event=stop)
    assert receiver.abandoned == [message]
    assert receiver.completed == []


# ═══════════════════════════════════════════════════════════ email


def test_the_acs_client_is_built_once_on_first_send(monkeypatch):
    from vibey.infrastructure.bootstrap.services.acs_email_sender import AcsEmailSender

    monkeypatch.setenv("ACS_CONNECTION_STRING", "endpoint=https://acs;accesskey=k")
    monkeypatch.setenv("ACS_SENDER_ADDRESS", "noreply@example.com")
    client = InMemoryEmailClient("msg-1")
    sender = AcsEmailSender(client_factory=client)

    assert sender.send(to=["a@example.com"], subject="s", html_body="<p>h</p>") == "msg-1"
    assert sender._get_client() is client
    assert client.connection_strings == ["endpoint=https://acs;accesskey=k"]


# ═══════════════════════════════════════════════════════════ ingress


def test_an_extension_allowlist_ignores_blank_entries():
    from vibey.infrastructure.bootstrap.services.extension_allowlist import ExtensionAllowlist

    allowlist = ExtensionAllowlist([".pdf", "", "PNG"])
    assert allowlist.allowed == frozenset({".pdf", ".png"})
    assert allowlist.allows("scan.PNG") is True
    assert allowlist._suffix("") == ""


def test_a_mime_allowlist_reports_its_set_and_rejects_a_missing_type():
    from vibey.infrastructure.bootstrap.services.mime_allowlist import MimeAllowlist

    allowlist = MimeAllowlist(["application/pdf"])
    assert allowlist.allowed == frozenset({"application/pdf"})
    assert allowlist.allows(None) is False


def test_a_rejected_classification_never_matches_an_extension():
    from vibey.infrastructure.bootstrap.services.magic_bytes import MagicBytes

    assert MagicBytes.extension_matches_kind("doc.pdf", "reject") is False
    assert MagicBytes.extension_matches_kind("", "pdf") is False


@pytest.mark.parametrize(
    "kwargs, counter",
    [
        ({"max_entries": 1}, "zip.too_many_entries"),
        ({"max_uncompressed_bytes": 1}, "zip.too_large"),
    ],
)
def test_zip_bomb_limits_bump_the_counter_they_were_given(kwargs, counter):
    from vibey.infrastructure.bootstrap.models.zip_bomb_error import ZipBombError
    from vibey.infrastructure.bootstrap.services.zip_safety import ZipSafety

    entry = SimpleNamespace(filename="a.bin", file_size=1000, compress_size=1000)
    archive = SimpleNamespace(infolist=lambda: [entry, entry])
    with pytest.raises(ZipBombError):
        ZipSafety.enforce_zip_safety_limits(
            archive, filename="a.zip", counter_name=counter, **kwargs
        )
    assert Counters.counter_snapshot()[counter] == 1


def test_the_sender_notification_throttle_reset_is_test_only(monkeypatch):
    from vibey.infrastructure.bootstrap.services.throttle import Throttle

    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError, match="test-only"):
        Throttle.reset_sender_notification_throttle()


# ═══════════════════════════════════════════════════════════ templates


def test_an_empty_table_renders_as_nothing():
    assert Templates._table([]) == ""


def test_the_dev_validation_notice_carries_the_triage_context():
    body = Templates.build_validation_notice_body(
        attachment_name="scan.pdf",
        correlation_id="cid-1",
        sender="a@example.com",
        issues=[],
        audience="dev",
        product_name="report",
        sender_send_failed=True,
        queue="ingest",
    )
    assert "Sender-facing notice ALSO failed" in body
    assert "queue" in body and "ingest" in body


def test_the_dev_unprocessable_notice_includes_the_email_identifiers():
    from vibey.infrastructure.bootstrap.models.unprocessable_reason import UnprocessableReason

    _, _, _, dev_body = Templates.build_unprocessable_notification(
        failure_reason=list(UnprocessableReason)[0],
        sender="a@example.com",
        attachment_summary=[
            {
                "name": "scan.pdf",
                "size": 10,
                "mime": "application/pdf",
                "classification": "pdf",
                "reject_reason": "",
            }
        ],
        correlation_id="cid-1",
        email_subject="Monthly report",
        email_id="msg-42",
    )
    assert "Monthly report" in dev_body
    assert "msg-42" in dev_body


# ═══════════════════════════════════════════════════════════ health


def test_an_azure_handler_on_a_named_logger_is_found_too(monkeypatch):
    from vibey.infrastructure.bootstrap.services.health import Health

    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=k")

    class AzureMonitorLogExporterHandler(logging.Handler):
        def emit(self, record): ...

    logger = logging.getLogger("vibey.test.telemetry")
    handler = AzureMonitorLogExporterHandler()
    logger.addHandler(handler)
    root = logging.getLogger()
    saved = list(root.handlers)
    root.handlers.clear()
    try:
        assert Health.check_app_insights_logging()["status"] == "ok"
    finally:
        logger.removeHandler(handler)
        root.handlers[:] = saved


# ═══════════════════════════════════════════════════════════ retry


def broken_hook(*args: object, **kwargs: object) -> None:
    raise RuntimeError("hook broke")


def test_a_rate_limit_callback_that_raises_does_not_mask_the_original_error():
    from vibey.infrastructure.bootstrap.models.rate_limit_error import RateLimitError
    from vibey.infrastructure.bootstrap.services.retry import Retry

    decorate = Retry.build_retry(
        operation="ai.call",
        retry_on=RateLimitError,
        max_attempts=1,
        wait_min_seconds=0,
        wait_max_seconds=0,
        counter_namespace="ai",
        rate_limit_callback=broken_hook,
    )

    @decorate
    def call():
        raise RateLimitError("429")

    with pytest.raises(RateLimitError):
        call()
    assert Counters.counter_snapshot()["ai.calls.rate_limit_or_http_error"] == 1


def test_an_exhausted_retry_is_labelled_by_what_finally_failed():
    from vibey.infrastructure.bootstrap.models.rate_limit_error import RateLimitError
    from vibey.infrastructure.bootstrap.services.retry import Retry

    decorate = Retry.build_retry(
        operation="ai.call",
        retry_on=RateLimitError,
        max_attempts=2,
        wait_min_seconds=0,
        wait_max_seconds=0,
        counter_namespace="ai",
        reraise=False,
    )

    @decorate
    def call():
        raise RateLimitError("429")

    from tenacity import RetryError

    with pytest.raises(RetryError):
        call()
    assert Counters.counter_snapshot()["ai.calls.rate_limit_or_http_error"] == 1


# ═══════════════════════════════════════════════════ correlation filter


def test_the_correlation_filter_survives_a_broken_context_var(monkeypatch):
    class Exploding:
        def get(self):
            raise RuntimeError("context var is unreadable")

    monkeypatch.setitem(CorrelationFilter._VARS, "correlation_id", Exploding())
    record = logging.LogRecord("svc", logging.INFO, __file__, 1, "m", None, None)
    assert CorrelationFilter().filter(record) is True


# ═══════════════════════════════════════════════════════════ pdf_safety


def stripping_except(broken: object):
    """`PdfSafety._strip_keys`, raising on one object."""
    from vibey.infrastructure.bootstrap.services.pdf_safety import PdfSafety

    def strip(obj, keys):
        if obj is broken:
            raise RuntimeError("object exploded")
        return PdfSafety._strip_keys(obj, keys)

    return strip


def test_a_scrubber_that_raises_on_one_field_still_does_the_others():
    from vibey.infrastructure.bootstrap.services.pdf_safety import PdfSafety

    bad, good = {"/A": 1}, {"/A": 2}
    reader = SimpleNamespace(trailer={"/Root": {"/AcroForm": {"/Fields": [bad, good]}}}, pages=[])
    PdfSafety.sanitize_pdf_for_passthrough(reader, strip_keys=stripping_except(bad))
    assert good == {}


def test_a_scrubber_that_raises_on_one_annotation_still_does_the_others():
    from vibey.infrastructure.bootstrap.services.pdf_safety import PdfSafety

    bad, good = {"/A": 1}, {"/A": 2}
    reader = SimpleNamespace(trailer={"/Root": {}}, pages=[{"/Annots": [bad, good]}])
    PdfSafety.sanitize_pdf_for_passthrough(reader, strip_keys=stripping_except(bad))
    assert good == {}
