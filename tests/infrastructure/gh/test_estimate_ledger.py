# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.billing_ledger_snapshot import (
    BillingLedgerSnapshot,
)
from vibey.infrastructure.gh.models.issue_observation import IssueObservation
from vibey.infrastructure.gh.repositories.delivery_estimate_ledger import DeliveryEstimateLedger
from vibey.infrastructure.gh.repositories.estimate_ledger import EstimateLedger
from vibey.infrastructure.gh.services.billing_ledger_reader import BillingLedgerReader
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.delivery_estimator import DeliveryEstimator
from vibey.infrastructure.gh.services.delivery_source_snapshot import DeliverySourceSnapshot
from vibey.infrastructure.gh.services.interfaces.billing_ledger_reader_interface import (
    BillingLedgerReaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.delivery_estimate_ledger_interface import (
    DeliveryEstimateLedgerInterface,
)
from vibey.infrastructure.gh.services.state_vector import StateVector
from vibey.infrastructure.gh.services.work_history_calculator import WorkHistoryCalculator


def _forecast(fingerprint: str = "fingerprint", dollars: float = 2.0):
    snapshot = DeliverySourceSnapshot(
        issues=(IssueObservation(1, "OPEN"),), source_revision="revision"
    )
    history = WorkHistoryCalculator().calculate(snapshot)
    return DeliveryEstimator().calculate(
        history,
        BillingUsage(dollars=dollars, budget_turns=1),
        state=StateVector.unknown(),
        recorded_at="2026-09-19T00:00:00Z",
        source_fingerprint=fingerprint,
    )


def test_billing_reader_uses_the_budget_brake_vocabulary(tmp_path: Path) -> None:
    source = tmp_path / "billing.jsonl"
    source.write_text(
        "\n".join(
            [
                json.dumps({"shard": {"format": "test"}}),
                json.dumps(
                    {
                        "kind": "TurnCompleted",
                        "produced_at": "2026-09-18T00:00:00Z",
                        "payload": {"cost_usd": 1.5},
                    }
                ),
                json.dumps(
                    {
                        "kind": "BudgetSpent",
                        "produced_at": "2026-09-18T00:00:05Z",
                        "payload": {"dollars": 2, "turns": 3},
                    }
                ),
                json.dumps(
                    {
                        "kind": "BudgetSpent",
                        "payload": {"dollars": 0, "turns": True},
                    }
                ),
                json.dumps({"kind": "PhaseTransitioned", "produced_at": "bad", "payload": {}}),
                json.dumps({"kind": "CapacityRejected", "payload": {}}),
                json.dumps({"kind": "HandoffInitiated", "payload": {}}),
                json.dumps({"kind": "ToolInvoked", "payload": {}}),
                json.dumps({"kind": "FileEdited", "payload": {}}),
                json.dumps({"kind": "ArtifactProduced", "payload": {}}),
                json.dumps({"kind": "UnclassifiedEvent", "payload": {}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    reader = BillingLedgerReader()
    result = reader.read(source)
    assert isinstance(reader, BillingLedgerReaderInterface)
    assert isinstance(result, BillingLedgerSnapshot)
    assert result.usage.dollars == 3.5
    assert result.usage.turn_completed_events == 1
    assert result.usage.budget_turns == 3
    assert result.usage.elapsed_seconds == 5.0
    assert result.usage.ledger_events == 10
    assert result.usage.phase_transition_events == 1
    assert result.usage.capacity_rejections == 1
    assert result.usage.handoffs == 1
    assert result.usage.tool_invocations == 1
    assert result.usage.file_edits == 1
    assert result.usage.artifacts_produced == 1
    untimed = tmp_path / "untimed.jsonl"
    untimed.write_text('{"kind": "PhaseTransitioned", "payload": {}}\n', encoding="utf-8")
    untimed_usage = reader.read(untimed).usage
    assert untimed_usage.elapsed_seconds is None
    assert untimed_usage.dollars is None


def test_billing_reader_does_not_turn_missing_or_corrupt_data_into_zero(tmp_path: Path) -> None:
    reader = BillingLedgerReader()
    missing = reader.read(tmp_path / "missing.jsonl")
    assert missing.usage.dollars is None
    assert missing.problems
    source = tmp_path / "bad.jsonl"
    source.write_text("not-json\n[]\n", encoding="utf-8")
    bad = reader.read(source)
    assert bad.usage.ledger_events is None
    assert len(bad.problems) == 2
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n", encoding="utf-8")
    assert "no event records" in reader.read(empty).problems[0]
    no_events = tmp_path / "header.jsonl"
    no_events.write_text('{"shard": {}}\n', encoding="utf-8")
    assert "no event records" in reader.read(no_events).problems[0]


def test_estimate_ledger_is_digest_linked_idempotent_and_human_readable(tmp_path: Path) -> None:
    ledger = DeliveryEstimateLedger()
    assert isinstance(ledger, DeliveryEstimateLedgerInterface)
    path = tmp_path / "estimates.jsonl"
    report = tmp_path / "docs" / "estimate.md"
    first = _forecast("a")
    second = _forecast("b")
    changed_billing = _forecast("a", dollars=4.0)
    assert ledger.record(first, path)
    assert not ledger.record(first, path)
    assert ledger.record(second, path)
    # Unpublished billing is not in the record, so it alone changes nothing (#1560).
    assert not ledger.record(changed_billing, path)
    assert ledger.record(replace(changed_billing, publish_billing=True), path)
    records = ledger.read(path)
    assert len(records) == 3
    assert records[0]["source_fingerprint"] == "a"
    ledger.write_report(changed_billing, report)
    assert "Continuous delivery estimate" in report.read_text(encoding="utf-8")
    envelopes = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert envelopes[1]["previous_digest"] == envelopes[0]["digest"]
    assert all(envelope["kind"] == "DeliveryEstimateRecorded" for envelope in envelopes)


@pytest.mark.parametrize(
    "mutator, message",
    [
        (lambda value: value.replace('"seq":1', '"seq":2'), "seq"),
        (
            lambda value: value.replace('"previous_digest":"' + "0" * 64, '"previous_digest":"bad'),
            "chain",
        ),
        (lambda value: value.replace('"digest":"', '"digest":"bad'), "digest"),
        (lambda value: "[]\n", "object"),
        (lambda value: '{"seq":1}\n', "previous_digest"),
    ],
)
def test_estimate_ledger_refuses_tampering(tmp_path: Path, mutator, message: str) -> None:
    path = tmp_path / "ledger.jsonl"
    ledger = DeliveryEstimateLedger()
    ledger.record(_forecast(), path)
    original = path.read_text(encoding="utf-8")
    path.write_text(mutator(original), encoding="utf-8")
    with pytest.raises((ValueError, TypeError), match=message):
        ledger.read(path)


def test_estimate_ledger_refuses_bad_existing_shape(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    path.write_text("not json\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not JSON"):
        DeliveryEstimateLedger().record(_forecast(), path)


def test_estimate_ledger_skips_blank_lines_and_checks_payload_and_seq_types(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    ledger = DeliveryEstimateLedger()
    ledger.record(_forecast(), path)
    original = path.read_text(encoding="utf-8")
    path.write_text("\n" + original, encoding="utf-8")
    assert len(ledger.read(path)) == 1
    legacy = json.loads(original)
    legacy.pop("input_digest")
    legacy["digest"] = EstimateLedger._digest(
        {key: value for key, value in legacy.items() if key != "digest"}
    )
    path.write_text(json.dumps(legacy) + "\n", encoding="utf-8")
    assert not ledger.record(_forecast(), path)

    envelope = json.loads(original)
    envelope["payload"] = []
    path.write_text(json.dumps(envelope) + "\n", encoding="utf-8")
    with pytest.raises(TypeError, match="no object payload"):
        ledger.read(path)

    envelope = json.loads(original)
    envelope["seq"] = "1"
    path.write_text(json.dumps(envelope) + "\n", encoding="utf-8")
    with pytest.raises(TypeError, match="seq must be an integer"):
        ledger.read(path)


def test_estimate_ledger_reports_unreadable_paths(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cannot read estimate ledger"):
        DeliveryEstimateLedger().read(tmp_path)
    assert DeliveryEstimateLedger._input_digest({"payload": []}) is None


def _ledger(tmp_path: Path, *events: tuple[str, dict[str, object]]) -> Path:
    source = tmp_path / "local.jsonl"
    records = [json.dumps({"shard": {"format": "test"}})]
    records.extend(
        json.dumps({"kind": kind, "produced_at": "2026-09-18T00:00:00Z", "payload": payload})
        for kind, payload in events
    )
    source.write_text("\n".join(records) + "\n", encoding="utf-8")
    return source


def _local_turn(prompt_ms: object, predicted_ms: object) -> tuple[str, dict[str, object]]:
    timings = {"prompt_ms": prompt_ms, "predicted_ms": predicted_ms}
    return "TurnCompleted", {"model_ms": 10, "server_timings": timings}


_TWO_TIMED_AND_ONE_PAID = (
    _local_turn(120.5, 800.0),
    _local_turn(79.5, 1000),
    ("TurnCompleted", {"cost_usd": 2.5}),
)


def test_generation_seconds_sum_the_server_timings_of_local_turns(tmp_path: Path) -> None:
    result = BillingLedgerReader().read(_ledger(tmp_path, *_TWO_TIMED_AND_ONE_PAID))

    assert result.usage.generation_seconds == 2.0
    assert result.usage.dollars == 2.5
    assert result.problems == ()


def test_an_untimed_local_turn_is_counted_and_reported_not_guessed(tmp_path: Path) -> None:
    source = _ledger(tmp_path, *_TWO_TIMED_AND_ONE_PAID, ("TurnCompleted", {"model_ms": 900}))

    result = BillingLedgerReader().read(source)

    assert result.usage.generation_seconds == 2.0
    assert result.problems == (
        "billing ledger: 1 of 3 local turn(s) carry no server timings (Ollama's"
        " OpenAI-compatible endpoint reports none), so generation_seconds covers 2",
    )


def test_no_local_turn_leaves_generation_seconds_unknown(tmp_path: Path) -> None:
    result = BillingLedgerReader().read(_ledger(tmp_path, ("BudgetSpent", {"dollars": 1})))

    assert result.usage.generation_seconds is None
    assert result.problems == ()


@pytest.mark.parametrize(
    "timings",
    [
        {"prompt_ms": True, "predicted_ms": 1},
        {"prompt_ms": -1, "predicted_ms": 1},
        {"prompt_ms": float("inf"), "predicted_ms": 1},
        {"predicted_ms": 1},
        "not-a-mapping",
    ],
)
def test_malformed_server_timings_are_untimed(tmp_path: Path, timings: object) -> None:
    source = _ledger(tmp_path, ("TurnCompleted", {"server_timings": timings}))

    result = BillingLedgerReader().read(source)

    assert result.usage.generation_seconds is None
    (problem,) = result.problems
    assert "1 of 1 local turn(s)" in problem


def test_a_turn_without_a_mapping_payload_is_not_a_local_turn(tmp_path: Path) -> None:
    source = tmp_path / "local.jsonl"
    source.write_text('{"kind": "TurnCompleted", "payload": 3}\n', encoding="utf-8")

    result = BillingLedgerReader().read(source)

    assert result.usage.generation_seconds is None
    assert result.problems == ()
