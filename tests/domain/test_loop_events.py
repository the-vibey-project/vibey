# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loops' ledger and measurement records (ADR-0046 sections 2 and 3, issue #547)."""

import dataclasses
import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest
from vibey.domain.engine.services.interfaces.string_value_interface import StringValueInterface

from vibey.domain.engine.models.adapter_exclusion import (
    AdapterExclusion,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.exclusion_reason import ExclusionReason
from vibey.domain.engine.models.loop_measurement import (
    LoopMeasurement,
)
from vibey.domain.engine.models.loop_routed_record import (
    LoopRoutedRecord,
)
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.paid_fallback_declaration import (
    PaidFallbackDeclaration,
)
from vibey.domain.engine.services.engine_loop import EngineLoop
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
ROUTE_ID = UUID(int=1)
SOVEREIGN = EngineLoop.LoopId("sovereignloop")
PAID = EngineLoop.LoopId("paidloop")


def _exclusion() -> AdapterExclusion:
    return AdapterExclusion(
        "sovereignloop", ExclusionReason.CIRCUIT_OPEN, capacity_state="WindowExhausted"
    )


def _routed(**overrides: object) -> LoopRoutedRecord:
    base: dict[str, object] = {
        "route_id": ROUTE_ID,
        "loop_id": SOVEREIGN,
        "engine_id": "gptossloop",
        "seat": "gpt-oss-20b",
        "model": "gpt-oss:20b",
        "switched": True,
        "reason": "resident",
        "route_ms": 12.5,
        "seat_depth": 3,
        "seat_oldest_wait_seconds": 41.0,
    }
    return LoopRoutedRecord(**{**base, **overrides})  # type: ignore[arg-type]


def _measurement(**overrides: object) -> LoopMeasurement:
    base: dict[str, object] = {
        "loop_id": SOVEREIGN,
        "subject": MeasurementSubject.REJECT,
        "at": NOW,
        "seat": "gpt-oss-20b",
        "engine_id": "sovereignloop",
        "model": "gpt-oss:20b",
    }
    return LoopMeasurement(**{**base, **overrides})  # type: ignore[arg-type]


def test_exclusion_reasons_are_exactly_the_nine_in_order() -> None:
    assert [r.value for r in ExclusionReason] == [
        "no_health_row",
        "not_installed",
        "conformance_failed",
        "authentication_stale",
        "circuit_open",
        "excluded_by_job",
        "missing_capability",
        "unroutable",
        "no_weight",
    ]


def test_an_adapter_exclusion_defaults_capacity_state_and_detail() -> None:
    exclusion = AdapterExclusion("claudeloop", ExclusionReason.NO_HEALTH_ROW)
    assert exclusion.capacity_state is None
    assert exclusion.detail == ""
    assert exclusion.to_payload() == {
        "engine_id": "claudeloop",
        "reason": "no_health_row",
        "capacity_state": None,
        "detail": "",
    }


def test_an_adapter_exclusion_carries_capacity_state_and_detail() -> None:
    exclusion = AdapterExclusion(
        "sovereignloop",
        ExclusionReason.CIRCUIT_OPEN,
        capacity_state="WindowExhausted",
        detail="unrecognized circuit state tripped",
    )
    payload = exclusion.to_payload()
    assert payload["capacity_state"] == "WindowExhausted"
    assert payload["detail"] == "unrecognized circuit state tripped"


def test_a_paid_fallback_declaration_names_the_fixed_loop_and_rule() -> None:
    declaration = PaidFallbackDeclaration(
        engine_id="claudeloop", invocation="subprocess", sovereign=(_exclusion(),)
    )
    assert declaration.to_payload() == {
        "loop_id": "paidloop",
        "engine_id": "claudeloop",
        "invocation": "subprocess",
        "sovereign_adapters": [
            {
                "engine_id": "sovereignloop",
                "reason": "circuit_open",
                "capacity_state": "WindowExhausted",
                "detail": "",
            }
        ],
        "rule": "sub-doctrine 8.a",
    }


def test_a_paid_only_pool_declares_an_empty_sovereign_list() -> None:
    payload = PaidFallbackDeclaration("claudeloop", "service", ()).to_payload()
    assert payload["sovereign_adapters"] == []


def test_an_invalid_invocation_is_refused() -> None:
    with pytest.raises(ValueError, match="invocation must be 'subprocess' or 'service'"):
        PaidFallbackDeclaration("claudeloop", "batch", ())


def test_a_loop_routed_record_matches_the_route() -> None:
    assert _routed().to_payload() == {
        "route_id": str(ROUTE_ID),
        "loop_id": "sovereignloop",
        "engine_id": "gptossloop",
        "seat": "gpt-oss-20b",
        "model": "gpt-oss:20b",
        "switched": True,
        "reason": "resident",
        "route_ms": 12.5,
        "seat_depth": 3,
        "seat_oldest_wait_seconds": 41.0,
    }
    unknown = _routed(model=None, seat_depth=None, seat_oldest_wait_seconds=None).to_payload()
    assert (unknown["model"], unknown["seat_depth"], unknown["seat_oldest_wait_seconds"]) == (
        None,
        None,
        None,
    )


def test_measurement_subjects_are_exactly_the_six() -> None:
    assert [s.value for s in MeasurementSubject] == [
        "route",
        "run",
        "reject",
        "switch",
        "probe",
        "dead_letter",
    ]


def test_a_loop_measurement_defaults_every_optional_field() -> None:
    record = _measurement().to_record()
    assert record["latency_ms"] is None
    assert record["waited_seconds"] is None
    assert record["queue_depth"] is None
    assert record["outcome"] == ""
    assert record["at"] == "2026-09-22T12:00:00+00:00"
    assert record["subject"] == "reject"
    assert record["loop_id"] == "sovereignloop"


def test_a_naive_measurement_instant_is_refused() -> None:
    measurement = _measurement(loop_id=PAID, subject=MeasurementSubject.RUN)
    with pytest.raises(ValueError, match="must be timezone-aware"):
        replace(measurement, at=datetime(2026, 9, 22, 12, 0))


def test_a_measurement_record_is_json_safe() -> None:
    measurement = _measurement(
        subject=MeasurementSubject.SWITCH,
        engine_id=None,
        latency_ms=210.5,
        outcome="gpt-oss-20b->qwen3-coder-30b",
    )
    assert json.loads(json.dumps(measurement.to_record()))["latency_ms"] == 210.5


def test_every_payload_is_json_safe() -> None:
    declaration = PaidFallbackDeclaration("claudeloop", "subprocess", (_exclusion(),))
    for payload in (_exclusion().to_payload(), declaration.to_payload(), _routed().to_payload()):
        assert json.loads(json.dumps(payload)) == payload


def test_no_record_carries_a_capacity_time_or_completion_field() -> None:
    forbidden = {"resets_at", "capacity", "credits", "complete", "success"}
    for cls in (AdapterExclusion, PaidFallbackDeclaration, LoopRoutedRecord, LoopMeasurement):
        assert not {f.name for f in dataclasses.fields(cls)} & forbidden


def test_the_new_event_kinds_round_trip_and_are_withheld_on_purpose() -> None:
    assert EventKind.LOOP_ROUTED.value == "LoopRouted"
    assert EventKind.PAID_FALLBACK_DECLARED.value == "PaidFallbackDeclared"
    kinds = list(EventKind)
    assert kinds.index(EventKind.LOOP_ROUTED) + 1 == kinds.index(EventKind.PAID_FALLBACK_DECLARED)
    for kind in (EventKind.LOOP_ROUTED, EventKind.PAID_FALLBACK_DECLARED):
        assert Ledger.event_kind_parser().parse(kind.value) is kind
        assert kind in PublicationPolicy.WITHHELD_KINDS
        assert (
            kind not in PublicationPolicy.DEFAULT_ALLOWLIST
            and kind not in PublicationPolicy.ENGINE_CHATTER
        )


def test_classes_satisfy_their_interfaces() -> None:
    assert isinstance(_exclusion(), AdapterExclusion)
    assert isinstance(PaidFallbackDeclaration("claudeloop", "service", ()), PaidFallbackDeclaration)
    assert isinstance(_routed(), LoopRoutedRecord)
    assert isinstance(_measurement(), LoopMeasurement)
    assert isinstance(ExclusionReason.NO_WEIGHT, StringValueInterface)
    assert isinstance(MeasurementSubject.PROBE, StringValueInterface)
