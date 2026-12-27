# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[gates]` in .vibey-gh.toml: the ladder of gate levels, read by the hooks, CI and vibey-gh."""

from __future__ import annotations

import copy
import tomllib
from typing import Any

import pytest

from vibey.infrastructure.gh.services.gate_ladder_service import GateLadderService

DECLARED = """
[gates]
levels = ["commit", "push", "feature", "integration", "release"]
test_shards = 4
compatibility_shards = 3

[gates.adds]
commit = ["lint"]
push = ["tests"]
feature = ["locks"]
integration = ["audit"]
release = ["floors"]

[gates.triggers]
pre-commit = "commit"
pre-push = "push"
pull-request-feature = "feature"
pull-request-integration = "integration"
pull-request-release = "release"
push = "release"
schedule = "release"
workflow_dispatch = "release"
merge_group = "release"

[gates.check.lint]
precommit = "ruff"
local = [["ruff", "check", "."]]

[gates.check.tests]
local = [["pytest"]]
when = ["src/**"]
unless = ["src/skip/**"]

[gates.check.locks]
ci = ["ci.yml:uv-lock"]

[gates.check.audit]
ci = ["ci.yml:gates:Gate 6 - bandit"]

[gates.check.floors]
after = "tests"
local = [["coverage", "report"], ["coverage", "report", "--include=x"]]
"""


def declared() -> dict[str, Any]:
    return copy.deepcopy(tomllib.loads(DECLARED))


def service(data: dict[str, Any] | None = None) -> GateLadderService:
    return GateLadderService.parse(data or declared())


def test_each_level_holds_every_check_of_the_levels_below_it() -> None:
    ladder = service()
    names = [level.name for level in ladder.ladder.levels]
    for lower, upper in zip(names, names[1:], strict=False):
        assert set(ladder.check_ids(lower)) < set(ladder.check_ids(upper))
    assert ladder.check_ids("commit") == ("lint",)
    assert ladder.check_ids("release") == ("lint", "tests", "locks", "audit", "floors")


def test_checks_are_returned_with_their_commands() -> None:
    by_id = {check.id: check for check in service().checks("release")}
    assert by_id["floors"].after == "tests"
    assert by_id["floors"].local == (("coverage", "report"), ("coverage", "report", "--include=x"))
    assert by_id["lint"].precommit == "ruff"
    assert by_id["audit"].ci == ("ci.yml:gates:Gate 6 - bandit",)


@pytest.mark.parametrize(
    ("event", "base_ref", "level"),
    [
        ("pre-commit", "", "commit"),
        ("pre-push", "", "push"),
        ("pull_request", "feat/x", "feature"),
        ("pull_request", "develop", "integration"),
        ("pull_request", "main", "release"),
        ("pull_request", "", "release"),
        ("push", "develop", "release"),
        ("schedule", "", "release"),
        ("workflow_dispatch", "", "release"),
        ("merge_group", "", "release"),
        ("something_new", "", "release"),
    ],
)
def test_an_event_earns_the_declared_level_and_a_doubt_earns_the_top(
    event: str, base_ref: str, level: str
) -> None:
    assert service().level_for(event, base_ref, integration="develop", release="main") == level


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["gates"].update(levels=["commit", "commit"]), "twice"),
        (lambda d: d["gates"]["adds"].update(push=["tests", "lint"]), "added by both"),
        (lambda d: d["gates"]["adds"].update(push=["ghost"]), "no `[gates.check.ghost]`"),
        (lambda d: d["gates"]["adds"].update(push=[]), "adds nothing"),
        (lambda d: d["gates"]["adds"].update(nope=["x"]), "not a declared level"),
        (lambda d: d["gates"]["check"].update(orphan={}), "no level adds"),
        (lambda d: d["gates"]["triggers"].update({"pre-push": "nope"}), "not a declared level"),
        (lambda d: d["gates"]["triggers"].pop("pre-push"), "pre-push"),
        (
            lambda d: d["gates"]["triggers"].update({"pull-request-release": "commit"}),
            "lower than",
        ),
        (lambda d: d["gates"]["check"]["tests"].update(after="ghost"), "after"),
        (lambda d: d["gates"]["check"]["lint"].update(after="floors"), "after"),
        (lambda d: d["gates"]["check"]["lint"].update(stands_for=["floors"]), "stands for"),
        (lambda d: d["gates"]["check"]["lint"].update(typo=1), "unknown keys"),
        (lambda d: d["gates"]["check"]["lint"].update(local=["ruff"]), "list of commands"),
        (lambda d: d["gates"]["check"]["lint"].update(stands_for="tests"), "list of strings"),
        (lambda d: d["gates"].update(test_shards=0), "test_shards"),
        (lambda d: d["gates"].update(typo=1), "unknown keys"),
    ],
)
def test_a_broken_ladder_is_refused_at_load(change: Any, message: str) -> None:
    data = declared()
    change(data)
    with pytest.raises(ValueError, match=message.replace("[", r"\[").replace(".", r"\.")):
        service(data)


def test_a_missing_gates_table_is_refused() -> None:
    with pytest.raises(ValueError, match="gates"):
        GateLadderService.parse({})


def test_load_reads_the_file(tmp_path: Any) -> None:
    path = tmp_path / ".vibey-gh.toml"
    path.write_text(DECLARED, encoding="utf-8")
    assert GateLadderService.load(path).ladder.test_shards == 4


def test_applies_follows_when_and_unless() -> None:
    ladder = service()
    tests = {check.id: check for check in ladder.checks("release")}["tests"]
    assert ladder.applies(tests, ["src/a.py"])
    assert not ladder.applies(tests, ["docs/a.md"])
    assert not ladder.applies(tests, ["src/skip/a.py"])
    assert ladder.applies(tests, None), "an unreadable change set runs the check"
