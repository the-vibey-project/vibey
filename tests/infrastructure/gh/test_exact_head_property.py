# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A verdict about one head commit never stands for another, on every adapted forge (#809).

Three rules of `vibey.infrastructure.gh.services.pr_automation` carry that, each proved
here over the facts every adapter's `change_request_facts` produces: `evaluate` refuses an
event whose `expected_sha` is not the current head; `evaluate` asks for a review whenever
the recorded `review_sha` is not the current head; and `lineage_for` starts a new lineage
when the head moves.

The histories are seeded rather than drawn by a property library, so a failure is named by
its forge and seed and replays exactly.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.automation_state import AutomationState
from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.pr_automation import PrAutomation

KINDS = ("github", "gitlab", "forgejo")
SEEDS = range(25)


class _GitHubAnswers:
    """Answers every `gh pr view` with one set of facts."""

    executable = "fake-forge"

    def __init__(self, facts: Mapping[str, Any]) -> None:
        self.facts = dict(facts)

    def json(self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None) -> Any:
        del args, cwd, stdin
        return self.facts


def heads(seed: int) -> list[str]:
    """A history of 2 to 6 distinct commit names."""
    rng = random.Random(seed)
    wanted = rng.randint(2, 6)
    found: list[str] = []
    while len(found) < wanted:
        sha = f"{rng.getrandbits(160):040x}"
        if sha not in found:
            found.append(sha)
    return found


def _github_facts(head: str) -> dict[str, Any]:
    facts = {
        "number": 7,
        "title": "T",
        "body": "B",
        "state": "OPEN",
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": "",
        "statusCheckRollup": [
            {
                "name": "CI",
                "status": "COMPLETED",
                "conclusion": "SUCCESS",
                "startedAt": "2026-09-22T00:00:00Z",
                "completedAt": "2026-09-22T00:01:00Z",
                "detailsUrl": "",
            }
        ],
        "author": {"login": "owner"},
        "labels": [],
        "headRefOid": head,
        "headRefName": "topic",
        "baseRefName": "develop",
        "isCrossRepository": False,
        "changedFiles": 1,
    }
    assert set(Forge.CHANGE_REQUEST_FACT_KEYS) <= set(facts)
    return facts


def _forgejo_routes(head: str) -> dict[str, tuple[Any, str]]:
    pull = {
        "number": 7,
        "title": "T",
        "body": "B",
        "state": "open",
        "mergeable": True,
        "user": {"login": "owner"},
        "head": {"ref": "topic", "sha": head, "repo_id": 1},
        "base": {"ref": "develop", "repo_id": 1},
        "changed_files": 1,
    }
    statuses = f"repos/o/r/commits/{head}/statuses"
    reviews = "repos/o/r/pulls/7/reviews"
    return {
        "repos/o/r/pulls/7": (pull, ""),
        f"{statuses}?page=1&limit=50": ([{"context": "CI", "state": "success"}], ""),
        f"{statuses}?page=2&limit=50": ([], ""),
        f"{reviews}?page=1&limit=50": ([], ""),
    }


def _gitlab_routes(head: str) -> dict[str, tuple[Any, str]]:
    merge_request = {
        "iid": 7,
        "title": "T",
        "description": "B",
        "state": "opened",
        "has_conflicts": False,
        "author": {"username": "owner"},
        "sha": head,
        "source_branch": "topic",
        "target_branch": "develop",
        "source_project_id": 1,
        "target_project_id": 1,
    }
    project = "projects/o%2Fr"
    return {
        f"{project}/merge_requests/7": (merge_request, ""),
        f"{project}/repository/commits/{head}/statuses?page=1&per_page=100": (
            [{"name": "CI", "status": "success"}],
            "",
        ),
        f"{project}/merge_requests/7/approvals": ({"approved": False}, ""),
    }


def facts_at(kind: str, root: Path, head: str) -> dict[str, Any]:
    """What `kind`'s adapter says about change request 7 while its head is `head`."""
    forge: GitHubForge | GitLabForge | ForgejoForge
    if kind == "github":
        forge = GitHubForge(
            root=root, transport=_GitHubAnswers(_github_facts(head))
        ).for_repository("o/r")
    elif kind == "gitlab":
        transport = RoutedTransport(_gitlab_routes(head))
        forge = GitLabForge(root=root, repository="o/r", transport=transport)
    else:
        transport = RoutedTransport(_forgejo_routes(head))
        forge = ForgejoForge(root=root, repository="o/r", transport=transport)
    facts, problem = forge.change_request_facts(7)
    assert problem == "" and facts is not None, problem
    assert facts["headRefOid"] == head
    return facts


def _config(root: Path) -> GhConfig:
    return GhConfig(
        root=root, owner="owner", pr_automation=PrAutomationConfig(scan_workflows=("CI",))
    )


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("kind", KINDS)
def test_a_stale_expected_head_is_always_refused(kind: str, seed: int, tmp_path: Path) -> None:
    history, cfg = heads(seed), _config(tmp_path)
    for position, head in enumerate(history):
        facts = facts_at(kind, tmp_path, head)
        for earlier in history[:position]:
            verdict = PrAutomation.evaluate(facts, cfg, expected_sha=earlier)
            assert verdict.state == "blocked"
            assert verdict.reason == f"stale event for {earlier}; current head is {head}"


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("kind", KINDS)
def test_a_review_of_an_older_head_never_makes_the_current_one_ready(
    kind: str, seed: int, tmp_path: Path
) -> None:
    history, cfg = heads(seed), _config(tmp_path)
    for older, head in zip(history, history[1:], strict=False):
        facts = facts_at(kind, tmp_path, head)
        states = {
            reviewed: PrAutomation.evaluate(
                facts,
                cfg,
                expected_sha=head,
                stored=AutomationState(
                    lineage_sha=reviewed,
                    current_sha=reviewed,
                    review_sha=reviewed,
                    review_passed=True,
                ),
            ).state
            for reviewed in (older, head)
        }
        # The second leg keeps the first from being vacuous.
        assert states == {older: "review", head: "ready"}


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("kind", KINDS)
def test_the_lineage_restarts_on_every_head_move(kind: str, seed: int, tmp_path: Path) -> None:
    history = heads(seed)
    observed = [facts_at(kind, tmp_path, head)["headRefOid"] for head in history]
    for older, head in zip(observed, observed[1:], strict=False):
        stored = AutomationState(
            lineage_sha=older,
            current_sha=older,
            attempts=2,
            review_sha=older,
            review_passed=True,
            history=[{"sha": older}],
        )

        state = PrAutomation.lineage_for(stored, head)

        assert (state.lineage_sha, state.current_sha) == (head, head)
        assert (state.review_sha, state.attempts) == (None, 0)
        assert state.history == stored.history
