# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The un-taken sides of conditions in the bootstrap core: audit, middleware, ingress,
logging and notify. Each test drives the real function down the path that was unexercised."""

from __future__ import annotations

import logging

import pytest

from vibey.infrastructure.bootstrap.services._strict_logger import _StrictLogger
from vibey.infrastructure.bootstrap.services.attachment_classifier import AttachmentClassifier
from vibey.infrastructure.bootstrap.services.audit import Audit
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.json_log_formatter import JsonLogFormatter
from vibey.infrastructure.bootstrap.services.masking import Masking
from vibey.infrastructure.bootstrap.services.noise import Noise
from vibey.infrastructure.bootstrap.services.templates import Templates


@pytest.fixture(autouse=True)
def _fresh_counters() -> None:
    Counters._reset_counters()


def test_a_truncated_field_within_its_cap_is_kept_and_not_counted() -> None:
    extra = Audit.build_audit_extra("op", subject="short subject")
    assert extra["subject"] == "short subject"
    assert "audit.field_truncated.subject" not in Counters.counter_snapshot()


def test_a_truncated_field_past_its_cap_is_cut_and_counted() -> None:
    extra = Audit.build_audit_extra("op", subject="s" * 500)
    assert len(extra["subject"]) < 500
    assert Counters.counter_snapshot()["audit.field_truncated.subject"] == 1


def test_a_kind_without_a_size_cap_is_classified_and_a_matching_name_is_no_mismatch() -> None:
    classifier = AttachmentClassifier(size_caps={"zip": 5})
    result = classifier.classify(
        filename="report.pdf",
        content_type="application/pdf",
        size_bytes=10_000,
        content=b"%PDF-1.7",
    )
    assert result.allowed is True
    assert result.kind == "pdf"
    snapshot = Counters.counter_snapshot()
    assert "attachment.mismatched_extension" not in snapshot
    assert snapshot["attachment.classified.pdf"] == 1


def test_extra_fields_pass_through_the_strict_logger_when_debug_is_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DEBUG_LOGGING_ENABLED", raising=False)
    record = _StrictLogger("t").makeRecord(
        "t", logging.INFO, "f.py", 1, "m", (), None, extra={"mine": 1}
    )
    assert record.__dict__["mine"] == 1


def test_non_reserved_extra_fields_pass_the_strict_logger_when_debug_is_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEBUG_LOGGING_ENABLED", "1")
    record = _StrictLogger("t").makeRecord(
        "t", logging.INFO, "f.py", 1, "m", (), None, extra={"mine": 1, "also_mine": 2}
    )
    assert (record.__dict__["mine"], record.__dict__["also_mine"]) == (1, 2)


def test_extras_are_left_unmasked_when_masking_is_declined() -> None:
    record = logging.LogRecord("t", logging.INFO, "f.py", 1, "hi", None, None)
    record.__dict__["password"] = "hunter2"
    masked = JsonLogFormatter()._record_to_dict(record)
    plain = JsonLogFormatter(mask_extras=False)._record_to_dict(record)
    assert masked["password"] != "hunter2"
    assert plain["password"] == "hunter2"


def test_registering_an_empty_secret_key_name_is_ignored() -> None:
    before = set(Masking._SECRET_KEY_ALLOWLIST)
    Masking.register_secret_keys("", "Brand_New_Key")
    try:
        assert Masking._SECRET_KEY_ALLOWLIST - before == {"brand_new_key"}
    finally:
        Masking._SECRET_KEY_ALLOWLIST.discard("brand_new_key")


def test_registering_an_empty_or_known_noisy_logger_changes_nothing() -> None:
    before = list(Noise._DEFAULT_NOISY_LOGGERS)
    Noise.register_noisy_logger("")
    Noise.register_noisy_logger(before[0])
    assert before == Noise._DEFAULT_NOISY_LOGGERS


def test_the_validation_notice_to_triage_has_no_warning_when_the_sender_send_succeeded() -> None:
    body = Templates.build_validation_notice_body(
        attachment_name="a.pdf",
        correlation_id="c-1",
        sender="s@example.com",
        issues=[],
        audience="triage",
    )
    assert "Sender-facing notice ALSO failed" not in body
    assert "Validation observations" in body
