# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import json

import pytest

from tests.fakes.gh_cli import StandIn
from tests.fakes.gh_transport import ScriptedGhTransport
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
    transport = ScriptedGhTransport()

    result = IssueTriage.triage(rows, transport=transport)

    assert [x.number for x in result] == [1, 2]
    edits = [call for call in transport.calls if call[:2] == ["issue", "edit"]]
    assert any("--remove-label" in call and "vibey-gh:priority-low" in call for call in edits)
    assert any("--add-label" in call and IssueTriage.BUMPED in call for call in edits)


def test_bump_and_unbump_are_explicit_reversible_operations():
    transport = ScriptedGhTransport()

    IssueTriage.set_bump(7, True, transport)
    IssueTriage.set_bump(7, False, transport)

    edits = [call for call in transport.calls if call[:2] == ["issue", "edit"]]
    assert edits[0][-2:] == ["--add-label", IssueTriage.BUMPED]
    assert edits[1][-2:] == ["--remove-label", IssueTriage.BUMPED]


def test_fetch_open_issues_uses_the_whole_open_issue_set_and_excludes_pull_requests():
    listed = json.dumps([issue(1), "not an issue"])
    transport = ScriptedGhTransport(respond=lambda _args: (0, listed, ""))

    assert [row["number"] for row in IssueTriage.fetch_open_issues(transport=transport)] == [1]
    assert transport.calls[0][-1] == "number,title,body,labels,createdAt"


def test_a_sweep_reads_and_writes_through_the_transport_it_is_given():
    listed = json.dumps([issue(3, "bug")])
    transport = ScriptedGhTransport(
        respond=lambda args: (0, listed if args[:2] == ["issue", "list"] else "", "")
    )

    assert [x.number for x in IssueTriage.triage(transport=transport)] == [3]
    writes = [call for call in transport.calls if call[:2] != ["issue", "list"]]
    assert len(writes) == len(IssueTriage.LABEL_DEFINITIONS) + 1
    assert writes[-1][:3] == ["issue", "edit", "3"]


def test_ensure_labels_and_command_failures_are_reported():
    transport = ScriptedGhTransport()
    IssueTriage.ensure_labels(transport)
    assert len(transport.calls) == len(IssueTriage.LABEL_DEFINITIONS)

    denied = ScriptedGhTransport(respond=lambda _args: (1, "", "denied"))
    with pytest.raises(RuntimeError, match="^denied$"):
        IssueTriage._run("issue", "edit", "1", transport=denied)


def test_summary_handles_empty_and_bumped_rows():
    item = IssueTriage.rank(issue(4, "urgent", (IssueTriage.BUMPED,)))
    assert "bumped" in IssueTriage.summary([item])
    assert IssueTriage.summary([]).endswith("|---:|---|---|\n")


def _triage_services(**methods: object) -> CliServices:
    return CliServices(issue_triage=StandIn.over(IssueTriage, **methods))


def test_cli_reports_triage_command_failures(capsys):
    def denied(number, bumped, transport=None):
        raise RuntimeError("denied")

    services = _triage_services(set_bump=denied)

    assert Cli.main(["issue-triage", "bump", "--issue", "7"], services=services) == 1
    assert "vibey-gh: denied" in capsys.readouterr().err


def test_cli_dispatches_triage_actions(capsys):
    item = IssueTriage.rank(issue(7, "feature"))
    bumps: list[tuple[int, bool]] = []
    ensured: list[object] = []
    services = _triage_services(
        triage=lambda issues=None, transport=None: [item],
        set_bump=lambda number, bumped, transport=None: bumps.append((number, bumped)),
        ensure_labels=lambda transport=None: ensured.append(transport),
    )

    for argv in (
        ["sweep"],
        ["bump", "--issue", "7"],
        ["unbump", "--issue", "7"],
        ["ensure-labels"],
    ):
        assert Cli.main(["issue-triage", *argv], services=services) == 0

    assert bumps == [(7, True), (7, False)]
    assert len(ensured) == 1
    assert "Issue triage order" in capsys.readouterr().out
