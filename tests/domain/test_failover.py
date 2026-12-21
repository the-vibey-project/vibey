# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Failover and handback, the pure half (ADR-0070)."""

from dataclasses import fields
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.failover_cause import FailoverCause
from vibey.domain.engine.models.failover_kind import FailoverKind
from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.probe_verdict import ProbeVerdict
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.failover import Failover
from vibey.domain.engine.services.failover_status import FailoverStatus
from vibey.domain.engine.services.interfaces.capacity_signal_classifier_interface import (
    CapacitySignalClassifierInterface,
)
from vibey.domain.engine.services.interfaces.failover_policy_interface import (
    FailoverPolicyInterface,
)
from vibey.domain.engine.services.interfaces.probe_verdict_reader_interface import (
    ProbeVerdictReaderInterface,
)

NOW = datetime(2026, 9, 25, 18, 0, tzinfo=UTC)
SETTINGS = FailoverSettings()


def test_the_singletons_satisfy_their_interfaces() -> None:
    assert isinstance(Failover.failover_policy(), FailoverPolicyInterface)
    assert isinstance(Failover.capacity_signals(), CapacitySignalClassifierInterface)


def test_the_kinds_are_the_ledgers_own() -> None:
    assert FailoverKind.FAILED_OVER.value == EventKind.ENGINE_FAILED_OVER.value
    assert FailoverKind.PROBED.value == EventKind.ENGINE_PROBED.value
    assert FailoverKind.HANDED_BACK.value == EventKind.ENGINE_HANDED_BACK.value


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        ("rate_limit", WindowExhausted(resets_at=None, rate_limit_type="rate_limit")),
        ("billing_error", CreditsExhausted()),
        ("authentication_failed", AuthenticationFailed(detail="authentication_failed")),
        ("overloaded", Available()),
        ("server_error", Available()),
        ("unknown", Available()),
    ],
)
def test_stopfailure_error_types_classify(error: str, expected: object) -> None:
    assert Failover.capacity_signals().classify(error) == expected


def test_an_auth_error_keeps_its_detail() -> None:
    assert Failover.capacity_signals().classify("account_on_hold", "held") == AuthenticationFailed(
        "held"
    )


def test_credits_never_carry_a_clock() -> None:
    assert "resets_at" not in {f.name for f in fields(CreditsExhausted)}


def test_a_window_without_a_reset_probes_after_the_interval() -> None:
    plan = Failover.failover_policy().plan(WindowExhausted(), now=NOW, settings=SETTINGS)
    assert plan is not None
    assert plan.cause is FailoverCause.WINDOW
    assert plan.target_engine == "gptossloop"
    assert plan.effort is Effort.ULTRA
    assert plan.probe_not_before == NOW + timedelta(minutes=30)


def test_a_stated_reset_only_schedules_the_probe() -> None:
    resets = NOW + timedelta(days=4)
    plan = Failover.failover_policy().plan(
        WindowExhausted(resets_at=resets), now=NOW, settings=SETTINGS
    )
    assert plan is not None and plan.probe_not_before == resets


@given(st.integers(min_value=1, max_value=10**7))
def test_credits_probe_on_the_interval_never_on_a_reset(seconds: int) -> None:
    settings = FailoverSettings(probe_interval=timedelta(seconds=seconds))
    plan = Failover.failover_policy().plan(CreditsExhausted(), now=NOW, settings=settings)
    assert plan is not None
    assert plan.cause is FailoverCause.CREDITS
    assert plan.probe_not_before == NOW + timedelta(seconds=seconds)


@pytest.mark.parametrize("state", [Available(), AuthenticationFailed()])
def test_no_failover_without_a_capacity_rejection(state: object) -> None:
    assert Failover.failover_policy().plan(state, now=NOW, settings=SETTINGS) is None  # type: ignore[arg-type]


def test_a_switched_off_failover_plans_nothing() -> None:
    off = FailoverSettings(enabled=False)
    assert Failover.failover_policy().plan(CreditsExhausted(), now=NOW, settings=off) is None


def test_settings_refuse_nonsense() -> None:
    with pytest.raises(ValueError, match="probe_interval"):
        FailoverSettings(probe_interval=timedelta(0))
    with pytest.raises(ValueError, match="target_engine"):
        FailoverSettings(target_engine="")


def test_capacity_outranks_a_completion_claim() -> None:
    assert Failover.failover_policy().outranks_completion(CreditsExhausted())
    assert Failover.failover_policy().outranks_completion(WindowExhausted())
    assert not Failover.failover_policy().outranks_completion(Available())


def _rec(kind: FailoverKind, minutes: int, **payload: object) -> FailoverRecord:
    return FailoverRecord(kind=kind, at=NOW + timedelta(minutes=minutes), payload=payload)


def test_status_with_no_records_is_idle() -> None:
    status = Failover.failover_policy().status(())
    assert status == FailoverStatus(active=False, failover=None, probe_ok=None)
    assert not status.may_hand_back
    assert not status.probe_due(NOW)


def test_handback_needs_a_successful_probe_after_the_failover() -> None:
    failover = _rec(FailoverKind.FAILED_OVER, 0, probe_not_before=NOW.isoformat())
    failed_probe = _rec(FailoverKind.PROBED, 1, ok=False)
    status = Failover.failover_policy().status([failover, failed_probe])
    assert status.active and not status.may_hand_back
    ok_probe = _rec(FailoverKind.PROBED, 2, ok=True)
    later_ok = _rec(FailoverKind.PROBED, 3, ok=True)
    status = Failover.failover_policy().status([failover, failed_probe, ok_probe, later_ok])
    assert status.may_hand_back and status.probe_ok == ok_probe


def test_a_probe_before_any_failover_counts_for_nothing() -> None:
    early = _rec(FailoverKind.PROBED, -1, ok=True)
    stray = _rec(FailoverKind.HANDED_BACK, -1)
    failover = _rec(FailoverKind.FAILED_OVER, 0)
    status = Failover.failover_policy().status([early, stray, failover])
    assert status.active and status.probe_ok is None


def test_a_new_failover_resets_the_probe() -> None:
    records = [
        _rec(FailoverKind.FAILED_OVER, 0),
        _rec(FailoverKind.PROBED, 1, ok=True),
        _rec(FailoverKind.HANDED_BACK, 2),
    ]
    assert not Failover.failover_policy().status(records).active
    records.append(_rec(FailoverKind.FAILED_OVER, 3))
    status = Failover.failover_policy().status(records)
    assert status.active and status.probe_ok is None


def test_untrusted_records_are_ignored() -> None:
    forged = FailoverRecord(FailoverKind.FAILED_OVER, NOW, {}, trusted=False)
    assert not Failover.failover_policy().status([forged]).active


def test_probe_due_follows_the_schedule() -> None:
    later = NOW + timedelta(hours=1)
    status = Failover.failover_policy().status(
        [_rec(FailoverKind.FAILED_OVER, 0, probe_not_before=later.isoformat())]
    )
    assert not status.probe_due(NOW)
    assert status.probe_due(later)
    unscheduled = Failover.failover_policy().status([_rec(FailoverKind.FAILED_OVER, 0)])
    assert unscheduled.probe_due(NOW)


def test_rows_read_into_records_and_skip_what_is_unknown() -> None:
    rows = [
        {"kind": "EngineFailedOver", "at": NOW.isoformat(), "payload": {"a": 1}},
        {"kind": "EngineProbed", "at": NOW.isoformat(), "payload": {}, "trusted": False},
        {"kind": "SomethingNewer", "at": NOW.isoformat(), "payload": {}},
        {"kind": "EngineProbed", "at": 5, "payload": {}},
        {"kind": "EngineProbed", "at": NOW.isoformat(), "payload": []},
    ]
    records = Failover.failover_policy().read_rows(rows)
    assert records == (
        FailoverRecord(FailoverKind.FAILED_OVER, NOW, {"a": 1}, True),
        FailoverRecord(FailoverKind.PROBED, NOW, {}, False),
    )


def test_only_a_probe_of_the_exhausted_engine_counts() -> None:
    failover = _rec(FailoverKind.FAILED_OVER, 0, from_engine="claudeloop")
    wrong = _rec(FailoverKind.PROBED, 1, ok=True, engine="gptossloop")
    assert not Failover.failover_policy().status([failover, wrong]).may_hand_back
    right = _rec(FailoverKind.PROBED, 2, ok=True, engine="claudeloop")
    assert Failover.failover_policy().status([failover, wrong, right]).probe_ok == right


def test_the_last_probe_is_the_latest_one_whether_or_not_it_succeeded() -> None:
    failover = _rec(FailoverKind.FAILED_OVER, 0)
    failed = _rec(FailoverKind.PROBED, 1, ok=False)
    status = Failover.failover_policy().status([failover, failed])
    assert status.last_probe == failed and status.probe_ok is None
    later = _rec(FailoverKind.PROBED, 2, ok=True)
    assert Failover.failover_policy().status([failover, failed, later]).last_probe == later
    # A new failover forgets the earlier failover's probes.
    renewed = Failover.failover_policy().status(
        [failover, failed, _rec(FailoverKind.FAILED_OVER, 3)]
    )
    assert renewed.last_probe is None


def test_a_probe_interval_postpones_the_next_probe_after_a_failed_one() -> None:
    interval = timedelta(minutes=30)
    failover = _rec(FailoverKind.FAILED_OVER, 0, probe_not_before=NOW.isoformat())
    assert Failover.failover_policy().status([failover]).probe_due(NOW, interval=interval)
    status = Failover.failover_policy().status([failover, _rec(FailoverKind.PROBED, 5, ok=False)])
    assert status.probe_due(NOW + timedelta(minutes=10))  # no interval: the schedule only
    assert not status.probe_due(NOW + timedelta(minutes=34), interval=interval)
    assert status.probe_due(NOW + timedelta(minutes=35), interval=interval)


@pytest.mark.parametrize(
    ("exit_code", "stdout", "ok", "detail"),
    [
        (0, '{"is_error": false, "subtype": "success"}', True, "success"),
        (0, '{"is_error": false}', True, "success"),
        (1, "", False, "exit 1"),
        (0, "not json", False, "the probe printed no JSON result"),
        (0, '{"is_error": true}', False, "the probe's result is an error"),
        (0, "[1]", False, "the probe's result is an error"),
    ],
)
def test_a_probe_succeeds_only_on_exit_zero_and_an_error_free_json_result(
    exit_code: int, stdout: str, ok: bool, detail: str
) -> None:
    assert Failover.probe_verdicts().read(exit_code, stdout) == ProbeVerdict(ok, detail)


def test_the_probe_verdict_reader_satisfies_its_interface() -> None:
    assert isinstance(Failover.probe_verdicts(), ProbeVerdictReaderInterface)


def test_the_default_probe_loads_no_project_or_local_settings_and_no_ambient_mcp_servers() -> None:
    """The probe is `claude -p` in a directory the worker chose; whatever settings or MCP
    configuration it finds there is code it would run (SD-01 s.4)."""
    argv = FailoverSettings().probe_argv
    assert argv[argv.index("--setting-sources") + 1] == "user"
    assert "--strict-mcp-config" in argv
