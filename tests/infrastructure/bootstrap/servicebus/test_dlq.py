# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.dlq_alarm`` and ``.dlq_digest``."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_service_bus import RecordingEmails, ScriptedDeadLetters
from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
from vibey.infrastructure.bootstrap.services.dlq_alarm import DlqAlarm
from vibey.infrastructure.bootstrap.services.dlq_digest import DlqDigest


@pytest.fixture
def alert_capture() -> list[tuple[list[str], str, str]]:
    received: list[tuple[list[str], str, str]] = []

    def sender(recipients: list[str], subject: str, body: str) -> None:
        received.append((recipients, subject, body))

    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])
    yield received
    Dispatcher.reset_state()


def test_dlq_growth_alarm_fires_critical(
    alert_capture: list[tuple[list[str], str, str]],
) -> None:
    DlqAlarm.reset_state()
    repo = ScriptedDeadLetters()
    # First sample: 0 DLQ messages
    result_1 = DlqAlarm.check_dlq_growth_rate(repo, alert_threshold=5)
    assert result_1["current"] == 0
    # Second sample: 10 DLQ messages — exceeds threshold by far
    repo.messages = [{}] * 10
    result_2 = DlqAlarm.check_dlq_growth_rate(repo, alert_threshold=5)
    assert result_2["current"] == 10
    assert result_2["delta"] == 10
    assert result_2["alerted"] == 1
    matched = [c for c in alert_capture if "growth rate exceeded" in c[1].lower()]
    assert matched


def test_run_dlq_digest_skips_empty(alert_capture: list) -> None:
    sb_repo = ScriptedDeadLetters()
    email_repo = RecordingEmails()
    result = DlqDigest.run_dlq_digest(
        sb_repo,
        email_repo,
        dev_recipients=["ops@example.com"],
        api_key="key",
        public_base_url="https://example.com",
    )
    assert result["email_sent"] is False
    assert result["skipped_reason"] == "empty"
    assert email_repo.sent == []


def test_run_dlq_digest_folds_pending_alerts(alert_capture: list) -> None:
    """DLQ empty, pending alerts populated → single email with digest section."""
    Dispatcher.alert_dev_team(AlertSeverity.ERROR, "thing broke", dedup_key="t1")
    Dispatcher.alert_dev_team(AlertSeverity.ERROR, "other thing", dedup_key="t2")
    sb_repo = ScriptedDeadLetters()
    email_repo = RecordingEmails()
    result = DlqDigest.run_dlq_digest(
        sb_repo,
        email_repo,
        dev_recipients=["ops@example.com"],
        api_key="key",
        public_base_url="https://example.com",
    )
    assert result["email_sent"] is True
    assert result["pending_alert_count"] == 2
    assert len(email_repo.sent) == 1
    body = email_repo.sent[0][2]
    assert "thing broke" in body
    assert "other thing" in body


def test_run_dlq_digest_with_entries_and_resubmit_link(alert_capture: list) -> None:
    sb_repo = ScriptedDeadLetters([{"attachment_name": "invoice.pdf", "reason": "ParseError"}])
    email_repo = RecordingEmails()
    result = DlqDigest.run_dlq_digest(
        sb_repo,
        email_repo,
        dev_recipients=["ops@example.com"],
        api_key="secret-key",
        public_base_url="https://example.com",
    )
    assert result["email_sent"] is True
    assert result["dlq_count"] == 1
    body = email_repo.sent[0][2]
    assert "/dlq/resubmit?token=" in body
    assert "invoice.pdf" in body


def test_run_dlq_digest_no_recipients(alert_capture: list) -> None:
    sb_repo = ScriptedDeadLetters([{"reason": "x"}])
    email_repo = RecordingEmails()
    result = DlqDigest.run_dlq_digest(
        sb_repo,
        email_repo,
        dev_recipients=[],
        api_key="",
        public_base_url="",
    )
    assert result["email_sent"] is False
    assert result["skipped_reason"] == "no_recipients"


def test_run_dlq_digest_without_an_api_key_sends_no_resubmit_link(alert_capture: list) -> None:
    sb_repo = ScriptedDeadLetters([{"attachment_name": "invoice.pdf", "reason": "ParseError"}])
    email_repo = RecordingEmails()
    result = DlqDigest.run_dlq_digest(
        sb_repo,
        email_repo,
        dev_recipients=["ops@example.com"],
        api_key="",
        public_base_url="https://example.com",
    )
    assert result["email_sent"] is True
    body = email_repo.sent[0][2]
    assert "/dlq/resubmit" not in body
    assert "invoice.pdf" in body
