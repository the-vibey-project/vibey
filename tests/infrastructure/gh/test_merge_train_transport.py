# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The merge train asks `gh` through the transport it is given (#480)."""

from __future__ import annotations

import json
from pathlib import Path

from tests.fakes.gh_transport import ScriptedGhTransport
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.verdict import Verdict

GATES = [{"name": gate, "status": "COMPLETED", "conclusion": "SUCCESS"} for gate in Verdict.GATES]


def test_train_reads_open_prs_through_the_transport() -> None:
    def respond(args: list[str]) -> tuple[int, str, str]:
        if args[:2] == ["pr", "list"]:
            return 0, json.dumps([{"number": 7}]), ""
        return 0, json.dumps({"number": 7, "statusCheckRollup": GATES}), ""

    gh = ScriptedGhTransport(respond=respond)

    found = Verdict.open_pull_requests(GhConfig(root=Path(".")), gh=gh)

    assert [pr["number"] for pr in found] == [7]
    assert [call[:2] for call in gh.calls] == [["pr", "list"], ["pr", "view"]]


def test_train_merge_uses_the_probe_shape() -> None:
    def respond(args: list[str]) -> tuple[int, str, str]:
        if args[1] == "view":
            return 1, "", "no such pull request\n"
        return 0, "", ""

    gh = ScriptedGhTransport(respond=respond)

    merged, bypassed, error = Verdict.merge(7, gh=gh)

    assert (merged, bypassed) == (False, False)
    assert error == "could not confirm #7 merged: no such pull request"
    assert gh.calls[0] == ["pr", "merge", "7", "--squash"]
