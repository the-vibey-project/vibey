# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Billing totals are measured where the ledger is and published nowhere (#1560)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_delivery_cli import _scripted_forecast_gh
from tests.infrastructure.gh.test_delivery_estimate import _full_usage, _history
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.delivery_estimator import DeliveryEstimator
from vibey.infrastructure.gh.services.state_vector import StateVector


def _forecast(usage: BillingUsage):
    return DeliveryEstimator().calculate(
        _history(),
        usage,
        state=StateVector.unknown(),
        recorded_at="2026-12-27T00:00:00Z",
        source_fingerprint="f",
        problems=("issues: unreadable", "billing ledger: 7 turn(s) untimed"),
    )


def test_the_published_forms_carry_no_billing_total_by_default() -> None:
    forecast = replace(
        _forecast(_full_usage()), billing_problems=("billing ledger: 7 turn(s) untimed",)
    )

    payload = forecast.event_payload()
    text = "\n".join(forecast.published_lines())

    assert payload["billing"] == {"published": False, "measured": True}
    assert payload["track_record"] == {"published": False}
    assert payload["problems"] == ["issues: unreadable"]
    assert "dollars" not in json.dumps(payload) and "turn" not in json.dumps(payload["billing"])
    assert "dollars" not in text and "turn(s)" not in text
    assert "billing: measured where this was recorded; totals are not published" in text
    assert "issues: unreadable" in text and "work unit(s) remain" in text
    assert "dollars=" in "\n".join(forecast.lines())  # the operator's terminal keeps them


def test_an_unmeasured_bill_is_said_to_be_unmeasured() -> None:
    text = "\n".join(_forecast(BillingUsage()).published_lines())

    assert "billing: not measured where this was recorded" in text


def test_publishing_billing_is_a_declared_choice() -> None:
    forecast = replace(_forecast(_full_usage()), publish_billing=True)

    assert forecast.event_payload() == forecast.as_dict()
    assert forecast.published_lines() == forecast.lines()
    assert EstimateConfig().forecast_publish_billing is False
    declared = EstimateConfig.from_table({"forecast": {"publish_billing": True}})
    assert declared.forecast_publish_billing is True
    with pytest.raises(ValueError, match="publish_billing"):
        EstimateConfig.from_table({"forecast": {"publish_billing": "yes"}})


def test_the_command_records_and_reports_without_totals(
    tmp_path: Path, monkeypatch, capsys, fake_gh
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vibey-gh.toml").write_text('[platform]\nrepository = "owner/repo"\n')
    _scripted_forecast_gh(fake_gh)
    (tmp_path / ".vibey").mkdir()
    (tmp_path / ".vibey" / "billing-ledger.jsonl").write_text(
        json.dumps(
            {
                "kind": "BudgetSpent",
                "produced_at": "2026-09-18T00:00:00Z",
                "payload": {"dollars": 4242.5, "turns": 3131},
            }
        )
        + "\n"
    )
    summary = tmp_path / "summary.md"

    assert Cli.main(["forecast", "--summary", str(summary)]) == 0

    assert "4242.5" in capsys.readouterr().out
    for path in (
        summary,
        tmp_path / "docs" / "estimate.md",
        tmp_path / ".vibey" / "delivery-estimates.jsonl",
    ):
        written = path.read_text()
        assert "4242.5" not in written and "3131" not in written
