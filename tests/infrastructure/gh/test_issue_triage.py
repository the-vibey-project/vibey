# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from argparse import Namespace
from unittest.mock import patch

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.services.issue_triage import IssueTriage


def issue(number=1, title="A feature", labels=(), created="2026-01-01T00:00:00Z"):
    return {
        "number": number,
        "title": title,
        "body": "",
        "labels": [{"name": x} for x in labels],
        "createdAt": created,
    }


def test_classification_prefers_explicit_labels_and_falls_back_conservatively():
    assert IssueTriage.classify(issue(title="security outage")) == "critical"
    assert IssueTriage.classify(issue(title="bug: crash")) == "high"
    assert IssueTriage.classify(issue(title="add Fedora support")) == "medium"
    assert IssueTriage.classify(issue(title="Question")) == "low"
    assert (
        IssueTriage.classify(issue(labels=("priority: critical",), title="feature")) == "critical"
    )


def test_rank_orders_bumped_then_priority_then_oldest():
    values = [
        IssueTriage.rank(issue(1, "new high", ("vibey-gh:priority-high",), "2026-02-01")),
        IssueTriage.rank(issue(2, "bumped", (IssueTriage.BUMPED,), "2026-12-01")),
        IssueTriage.rank(issue(3, "old high", ("vibey-gh:priority-high",), "2026-01-01")),
    ]
    assert [x.number for x in sorted(values, key=lambda x: x.rank)] == [2, 3, 1]


def test_sweep_reconciles_all_issues_and_removes_stale_managed_labels():
    rows = [issue(2, "bug", ("vibey-gh:priority-low",)), issue(1, "feature", (IssueTriage.BUMPED,))]
    forge = RecordingForge(create_label=(True, ""), edit_issue_labels=(True, ""))
    result = IssueTriage.triage(rows, forge=forge)
    assert [x.number for x in result] == [1, 2]
    edits = [call for call in forge.calls if call[0] == "edit_issue_labels"]
    assert any("vibey-gh:priority-low" in dict(call[2:])["remove"] for call in edits)
    assert any(IssueTriage.BUMPED in dict(call[2:])["add"] for call in edits)


def test_bump_and_unbump_are_explicit_reversible_operations():
    forge = RecordingForge(create_label=(True, ""), edit_issue_labels=(True, ""))
    IssueTriage.set_bump(7, True, forge=forge)
    IssueTriage.set_bump(7, False, forge=forge)
    edits = [call for call in forge.calls if call[0] == "edit_issue_labels"]
    assert edits == [
        ("edit_issue_labels", 7, ("add", [IssueTriage.BUMPED]), ("remove", [])),
        ("edit_issue_labels", 7, ("add", []), ("remove", [IssueTriage.BUMPED])),
    ]


def test_fetch_open_issues_uses_the_whole_open_issue_set():
    forge = RecordingForge(open_issue_summaries=(({"number": 1},), ""))
    assert IssueTriage.fetch_open_issues(forge=forge) == [{"number": 1}]
    assert forge.calls == [("open_issue_summaries", ("limit", 1000))]


def test_a_sweep_reads_and_writes_through_the_forge_it_is_given():
    forge = RecordingForge(
        create_label=(True, ""),
        open_issue_summaries=((issue(3, "bug"),), ""),
        edit_issue_labels=(True, ""),
    )
    assert [x.number for x in IssueTriage.triage(forge=forge)] == [3]
    assert len(forge.calls) == len(IssueTriage.LABEL_DEFINITIONS) + 2


def test_forge_refusals_are_reported():
    with pytest.raises(RuntimeError, match="denied"):
        IssueTriage.ensure_labels(RecordingForge(create_label=(False, "denied")))
    with pytest.raises(RuntimeError, match="unread"):
        IssueTriage.fetch_open_issues(forge=RecordingForge(open_issue_summaries=((), "unread")))


def test_summary_handles_empty_and_bumped_rows():
    item = IssueTriage.rank(issue(4, "urgent", (IssueTriage.BUMPED,)))
    assert "bumped" in IssueTriage.summary([item])
    assert IssueTriage.summary([]).endswith("|---:|---|---|\n")


def test_cli_reports_triage_command_failures(capsys):
    with patch.object(IssueTriage, "set_bump", side_effect=RuntimeError("denied")):
        assert Cli._issue_triage(Namespace(action="bump", issue=7, services=CliServices())) == 1
    assert "vibey-gh: denied" in capsys.readouterr().err


def test_cli_dispatches_triage_actions(capsys):
    item = IssueTriage.rank(issue(7, "feature"))
    with (
        patch.object(IssueTriage, "triage", return_value=[item]),
        patch.object(IssueTriage, "set_bump") as set_bump,
        patch.object(IssueTriage, "ensure_labels") as ensure_labels,
    ):
        assert Cli._issue_triage(Namespace(action="sweep", issue=None, services=CliServices())) == 0
        assert Cli._issue_triage(Namespace(action="bump", issue=7, services=CliServices())) == 0
        assert Cli._issue_triage(Namespace(action="unbump", issue=7, services=CliServices())) == 0
        assert (
            Cli._issue_triage(Namespace(action="ensure-labels", issue=None, services=CliServices()))
            == 0
        )
    assert set_bump.call_args_list[0].args == (7, True)
    assert set_bump.call_args_list[1].args == (7, False)
    ensure_labels.assert_called_once()
    assert "Issue triage order" in capsys.readouterr().out
