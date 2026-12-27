# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The last remaining branches: alerting failures, optional extras, and rendering edges.

Almost everything here is an ``except`` arm around an alert or an optional import. The
shared contract is that the surrounding operation keeps its result: telling somebody
about a problem is never allowed to become the problem.
"""

from __future__ import annotations

import logging
import sys
import threading
import time

import pytest

import vibey.infrastructure.bootstrap.services.config_refresh as config_refresh_mod
from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
from vibey.infrastructure.bootstrap.services.budget_guard import BudgetGuard
from vibey.infrastructure.bootstrap.services.config_refresh import ConfigRefresh
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
from vibey.infrastructure.bootstrap.services.dlq_alarm import DlqAlarm
from vibey.infrastructure.bootstrap.services.dlq_digest import DlqDigest
from vibey.infrastructure.bootstrap.services.governance import Governance
from vibey.infrastructure.bootstrap.services.health import Health
from vibey.infrastructure.bootstrap.services.phase_result import PhaseResult
from vibey.infrastructure.bootstrap.services.scheduler import Scheduler
from vibey.infrastructure.bootstrap.services.soft_fail_result import SoftFailResult
from vibey.infrastructure.bootstrap.services.subscription import Subscription


@pytest.fixture(autouse=True)
def reset():
    Counters._reset_counters()
    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(lambda *a: None, recipients=["ops@example.com"])
    yield
    Dispatcher.reset_state()


@pytest.fixture
def broken_alerting(monkeypatch):
    """Alerting that cannot be imported, so every caller's alert step raises."""
    monkeypatch.setitem(sys.modules, "vibey.infrastructure.bootstrap.services.dispatcher", None)


# ═══════════════════════════════════════════════════════ alert guards


def test_a_soft_fail_still_records_when_alerting_is_broken(broken_alerting):
    with SoftFailResult.soft_fail(operation="ai.summary", counter_name="ai.summary.failed") as ctx:
        raise ValueError("model returned nothing")
    assert ctx["degraded"] is True
    assert ctx["reason"] == "ValueError"
    assert Counters.counter_snapshot()["ai.summary.failed"] == 1


def test_a_phase_failure_is_recorded_even_when_alerting_is_broken(broken_alerting):
    def boom():
        raise RuntimeError("config store unreachable")

    result = PhaseResult.run_phase("load-config", boom, namespace="svc")
    assert result.ok is False
    assert Counters.counter_snapshot()["svc.load-config.failed"] == 1


def test_a_subscription_alert_that_fails_does_not_propagate(broken_alerting):
    assert (
        Subscription._fire_critical_alert("sub.renew", RuntimeError("gone"), "resource gone")
        is None
    )


def test_a_watchdog_alert_that_fails_still_stamps_the_last_alert_time(broken_alerting):
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    Heartbeat._last_watchdog_alert_at = 0.0
    stop = threading.Event()
    thread = Heartbeat.start_consumer_watchdog(
        stop,
        interval_seconds=0.05,
        silence_threshold_seconds=1.0,
        iteration_age=lambda: 9999.0,
    )
    deadline = time.monotonic() + 3.0
    while Heartbeat._last_watchdog_alert_at == 0.0 and time.monotonic() < deadline:
        time.sleep(0.02)
    stop.set()
    thread.join(timeout=2.0)
    assert Heartbeat._last_watchdog_alert_at != 0.0
    Heartbeat._last_watchdog_alert_at = 0.0


def test_an_http_crash_is_re_raised_even_when_alerting_is_broken(broken_alerting):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from vibey.infrastructure.bootstrap.services.fastapi_middleware import FastapiMiddleware

    app = FastAPI()
    FastapiMiddleware.install_middleware(app)

    @app.get("/boom")
    def boom():
        raise RuntimeError("handler exploded")

    @app.get("/five-hundred")
    def five_hundred():
        from fastapi.responses import Response

        return Response(status_code=503)

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/boom").status_code == 500
    assert client.get("/five-hundred").status_code == 503


def test_a_scheduler_alert_that_fails_still_yields_the_default_trigger(broken_alerting):
    trigger = Scheduler.parse_cron_trigger("not a cron expression")
    assert trigger is not None


# ═══════════════════════════════════════════════════════ scheduler


def test_the_default_trigger_is_a_cron_trigger():
    from apscheduler.triggers.cron import CronTrigger

    assert isinstance(Scheduler._default_trigger(), CronTrigger)


def test_without_apscheduler_parsing_a_cron_expression_is_an_import_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "apscheduler.triggers.cron", None)
    # Pins the two things the message must keep: which feature is missing, and an install
    # that can actually succeed. It read "scheduler.* extra" when the guard named the
    # retired `vibey-bootstrap[scheduler]`; the extra is gone, the distribution is not.
    with pytest.raises(ImportError, match=r"scheduler dependencies.*vibey\[bootstrap-all\]"):
        Scheduler.parse_cron_trigger("0 * * * *")


# ═══════════════════════════════════════════════════════ config refresh


def test_a_build_without_the_bootstrap_package_logs_and_moves_on(monkeypatch, caplog):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setitem(sys.modules, "vibey.bootstrap.bootstrap.services.package_facade", None)
    with caplog.at_level(logging.DEBUG, logger=config_refresh_mod.__name__):
        ConfigRefresh.refresh_log_flags()
    assert "no bootstrap importable" in caplog.text


class UnreachableFacade:
    def refresh_setting(self, *names: str) -> None:
        raise RuntimeError("App Config unreachable")


def test_a_remote_read_failure_is_counted_even_when_alerting_is_broken(
    monkeypatch, broken_alerting
):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    ConfigRefresh.refresh_log_flags(facade=UnreachableFacade())
    assert Counters.counter_snapshot()["log_flag_refresh.remote_read_failed"] == 1


class RefusesToReapply(logging.Filter):
    """A logging filter that fails on the re-apply announcement, mid-refresh."""

    def filter(self, record: logging.LogRecord) -> bool:
        if "re-applying" in record.getMessage():
            raise RuntimeError("log handling is broken")
        return True


def test_a_refresh_that_crashes_outright_is_counted_not_raised(monkeypatch, caplog):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setenv("LOG_LEVEL", "ERROR")  # differs from the level set below
    logger = logging.getLogger(config_refresh_mod.__name__)
    refuses = RefusesToReapply()
    logger.addFilter(refuses)
    try:
        with caplog.at_level(logging.INFO):
            ConfigRefresh.refresh_log_flags(facade=object())
    finally:
        logger.removeFilter(refuses)
    assert Counters.counter_snapshot()["log_flag_refresh.crashed"] == 1
    assert "crashed" in caplog.text


# ═══════════════════════════════════════════════════════ subscription


class Raises:
    """A callable that always raises `error`."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __call__(self, *args: object, **kwargs: object) -> None:
        raise self.error


def test_a_gone_resource_with_no_recreate_handler_gives_up_loudly(caplog):
    from vibey.infrastructure.bootstrap.models.renewable_resource import RenewableResource
    from vibey.infrastructure.bootstrap.models.subscription_gone import SubscriptionGone
    from vibey.infrastructure.bootstrap.services.subscription import Subscription

    stop = threading.Event()
    with caplog.at_level(logging.ERROR):
        Subscription.renewal_loop(
            RenewableResource(id="s1", handle=object(), expires_at=None),
            stop_event=stop,
            renew_fn=Raises(SubscriptionGone("404")),
            recreate_fn=None,
            interval_seconds=0.01,
            operation="graph.subscription",
        )
    assert "no recreate handler" in caplog.text


def test_a_recreate_handler_that_also_fails_ends_the_loop(caplog):
    from vibey.infrastructure.bootstrap.models.renewable_resource import RenewableResource
    from vibey.infrastructure.bootstrap.models.subscription_gone import SubscriptionGone
    from vibey.infrastructure.bootstrap.services.subscription import Subscription

    stop = threading.Event()
    with caplog.at_level(logging.ERROR):
        Subscription.renewal_loop(
            RenewableResource(id="s1", handle=object(), expires_at=None),
            stop_event=stop,
            renew_fn=Raises(SubscriptionGone("404")),
            recreate_fn=Raises(RuntimeError("create quota exceeded")),
            interval_seconds=0.01,
            operation="graph.subscription",
        )
    assert "recreate failed" in caplog.text


# ═══════════════════════════════════════════════════════ Service Bus DLQ


def test_the_dlq_alarm_reset_is_test_only(monkeypatch):
    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError, match="test-only"):
        DlqAlarm.reset_state()


class DeadLetters:
    """A Service Bus repository whose dead-letter peek answers `waiting`, or raises it."""

    def __init__(self, waiting: int | Exception) -> None:
        self.waiting = waiting

    def peek_dead_letter_messages(self, *args: object, **kwargs: object) -> list[dict[str, str]]:
        if isinstance(self.waiting, Exception):
            raise self.waiting
        return [{}] * self.waiting


class Mailbox:
    def __init__(self) -> None:
        self.sent: list[tuple[object, ...]] = []

    def send_email(self, recipients: list[str], subject: str, body: str) -> None:
        self.sent.append((recipients, subject, body))


def test_a_dlq_peek_that_fails_reports_zeros(caplog):
    repo = DeadLetters(RuntimeError("namespace unreachable"))
    with caplog.at_level(logging.ERROR):
        assert DlqAlarm.check_dlq_growth_rate(repo) == {"current": 0, "delta": 0, "alerted": 0}
    assert "peek failed" in caplog.text


def test_dlq_growth_is_reported_even_when_alerting_is_broken(broken_alerting):
    DlqAlarm.reset_state()
    repo = DeadLetters(2)
    DlqAlarm.check_dlq_growth_rate(repo, alert_threshold=1)
    repo.waiting = 20
    result = DlqAlarm.check_dlq_growth_rate(repo, alert_threshold=1)
    assert result["delta"] == 18 and result["alerted"] == 0  # the alert itself failed


def test_a_resubmit_token_that_is_not_ours_is_rejected():
    from vibey.infrastructure.bootstrap.models.invalid_resubmit_token import InvalidResubmitToken
    from vibey.infrastructure.bootstrap.services.dlq_digest import DlqDigest
    from vibey.infrastructure.bootstrap.services.invalid_action_token import InvalidActionToken

    DlqDigest.verify_resubmit_token("secret", DlqDigest.issue_resubmit_token("secret"))
    other = InvalidActionToken.issue_action_token("secret", action="something-else", ttl_seconds=60)
    with pytest.raises(InvalidResubmitToken):
        DlqDigest.verify_resubmit_token("secret", other)


def test_a_digest_without_a_resubmit_url_says_how_to_resubmit():
    body = DlqDigest.build_dlq_digest_body(entries=[], resubmit_url=None)
    assert "resubmit CLI" in body


def test_a_digest_peek_that_fails_still_mails_the_pending_alerts(caplog):
    repo = DeadLetters(RuntimeError("namespace unreachable"))
    email = Mailbox()
    Dispatcher.alert_dev_team(AlertSeverity.ERROR, "something was already wrong")

    with caplog.at_level(logging.ERROR):
        result = DlqDigest.run_dlq_digest(
            repo,
            email,
            dev_recipients=["ops@example.com"],
            api_key="k",
            public_base_url="https://ops.example.com",
        )

    assert "peek failed" in caplog.text
    assert result == {
        "dlq_count": 0,
        "email_sent": True,
        "skipped_reason": None,
        "pending_alert_count": 1,
    }
    assert len(email.sent) == 1


# ═══════════════════════════════════════════════════════ governance


def test_committing_against_a_project_with_no_budget_records_the_spend():
    guard = BudgetGuard()
    guard.commit("unbudgeted", "monthly", 12.5)
    assert guard.check("unbudgeted", "monthly", 1.0).allowed is True


def test_the_module_level_budget_check_uses_the_default_guard():
    assert Governance.budget_guard("p", "monthly", 1.0).allowed is True


# ═══════════════════════════════════════════════════════ health


def test_app_config_health_needs_the_appconfiguration_extra(monkeypatch):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setenv("AZURE_APP_CONFIGURATION_CONNECTION_STRING", "Endpoint=https://x")
    monkeypatch.setitem(sys.modules, "azure.appconfiguration", None)
    monkeypatch.setitem(sys.modules, "azure.identity", None)
    assert Health.check_app_config_health()["status"] == "error"


def test_app_insights_health_is_ok_once_a_connection_string_is_present(monkeypatch):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=k")
    assert Health.check_app_insights_health() == {"status": "ok"}


def test_app_insights_logging_short_circuits_in_mock_mode(monkeypatch):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "1")
    assert Health.check_app_insights_logging() == {"status": "ok", "mock": True}


def test_app_insights_logging_finds_an_attached_azure_handler(monkeypatch):
    monkeypatch.setenv("USE_MOCK_BOOTSTRAP", "0")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=k")

    class AzureMonitorLogExporterHandler(logging.Handler):
        def emit(self, record): ...

    root = logging.getLogger()
    handler = AzureMonitorLogExporterHandler()
    root.addHandler(handler)
    try:
        assert Health.check_app_insights_logging()["status"] == "ok"
    finally:
        root.removeHandler(handler)
